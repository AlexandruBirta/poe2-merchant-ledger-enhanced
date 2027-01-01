"""The main window: Home, Items, Sales, Payout, Settings and Help."""

from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QEvent, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QFont,
    QGuiApplication,
    QIcon,
    QKeySequence,
    QPainter,
    QPixmap,
    QShortcut,
)
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ledger import APP_NAME, NOTICE, __version__, autostart
from ledger.app import Controller
from ledger.bar import BUTTONS
from ledger.flow import all_names
from ledger.home import earnings, next_step, open_hovers, setup_steps
from ledger.layout import CalibrationError
from ledger.matching import HOVER
from ledger.overlay import COLOURS
from ledger.payout import open_payout, past_payouts, pay, report, split_words, undo
from ledger.prices import amounts_words, currency_word, incomplete_tabs, price_words
from ledger.settings import PRICES_SIZES, SIZES
from ledger.theme import GREEN, MUTED, RED_TEXT, TEXT, YELLOW, scaled, style
from ledger.tray import app_icon
from ledger.window import (
    CornerPicker,
    LookFields,
    Pills,
    Preview,
    PricePanel,
    fit_columns,
    make_table,
    set_row_height,
    status,
    when,
)

# Symbols of the font that comes with Windows 10 and 11.
PAGES = {"Home": "\ue80f", "Items": "\ue719", "Sales": "\ue81c", "Payout": "\ue8c7"}
PAGES |= {"Settings": "\ue713", "Help": "\ue897"}
SYMBOLS = "Segoe MDL2 Assets"
GROUP_TITLES = {"SOLO": "Sold from Solo tabs", "GUILD": "Sold from Guild tabs", None: "Tab not known yet"}


def label(text: str = "", kind: str = "") -> QLabel:
    """Plain text on purpose: names from the game must never be taken for formatting."""
    result = QLabel(text, wordWrap=True, textFormat=Qt.TextFormat.PlainText)
    result.setProperty("kind", kind)
    return result


def card(*parts: QWidget | QHBoxLayout | QFormLayout | QVBoxLayout, title: str = "") -> QFrame:
    frame = QFrame()
    frame.setProperty("kind", "card")
    column = QVBoxLayout(frame)
    column.setContentsMargins(22, 18, 22, 20)
    column.setSpacing(10)
    if title:
        column.addWidget(label(title, "heading"))
    for part in parts:
        column.addWidget(part) if isinstance(part, QWidget) else column.addLayout(part)
    column.addStretch(1)
    return frame


def row(*parts: QWidget, stretch: bool = True) -> QHBoxLayout:
    line = QHBoxLayout()
    for part in parts:
        line.addWidget(part)
    if stretch:
        line.addStretch(1)
    return line


def symbol(sign: str, colour: str) -> QIcon:
    picture = QPixmap(56, 40)  # with a gap before the text
    picture.fill(Qt.GlobalColor.transparent)
    painter = QPainter(picture)
    font = QFont(SYMBOLS)
    font.setPixelSize(32)
    painter.setFont(font)
    painter.setPen(colour)
    painter.drawText(0, 0, 40, 40, Qt.AlignmentFlag.AlignCenter, sign)
    painter.end()
    return QIcon(picture)


def nav_symbol(sign: str, colour: str) -> QIcon:
    """Yellow on the open page."""
    icon = symbol(sign, colour)
    icon.addPixmap(symbol(sign, YELLOW).pixmap(56, 40), QIcon.Mode.Normal, QIcon.State.On)
    return icon


class MainWindow(QMainWindow):
    def __init__(self, controller: Controller, rebind: Callable[[str, str], bool], folder: Path):
        super().__init__()
        self.controller, self.store, self.settings = controller, controller.store, controller.settings
        self._rebind, self._folder = rebind, folder
        self._filling = False
        self.setWindowTitle(APP_NAME)
        self.pages, self.nav = QStackedWidget(), QButtonGroup(self)
        pages = self._home_page, self._items_page, self._sales_page, self._payout_page
        for page in (*pages, self._settings_page, self._help_page):
            self.pages.addWidget(page())
        self.side = self._sidebar()
        self.notice = label(NOTICE, "hint")
        right = QVBoxLayout()
        right.setContentsMargins(28, 24, 28, 14)
        right.setSpacing(12)
        right.addWidget(self.pages, 1)
        right.addWidget(self.notice)
        page = QWidget(objectName="page")
        whole = QHBoxLayout(page)
        whole.setContentsMargins(0, 0, 0, 0)
        whole.setSpacing(0)
        whole.addWidget(self.side)
        whole.addLayout(right, 1)
        self.setCentralWidget(page)
        page.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        page.setFocus()  # otherwise the first button is framed
        self.open_page("Home")
        for keys, steps in (("Ctrl++", 1), ("Ctrl+=", 1), ("Ctrl+-", -1), ("Ctrl+0", 0)):
            QShortcut(QKeySequence(keys), self, lambda steps=steps: self._step_size(steps))
        self._show_settings()
        self._use_sizes()
        self.resize((QSize(1360, 1040) * self.settings.window_size / 100).boundedTo(self._room()))
        self._clock = QTimer(self, interval=1000)
        self._clock.timeout.connect(self._show_status)
        controller.data_changed.connect(self._data_changed)

    def _sidebar(self) -> QWidget:
        bar = QWidget(objectName="sidebar")
        column = QVBoxLayout(bar)
        column.setContentsMargins(12, 20, 12, 16)
        column.setSpacing(4)
        name, self.logo = label("Merchant Ledger", "heading"), QLabel()
        name.setWordWrap(False)
        column.addLayout(row(self.logo, name))
        column.addSpacing(12)
        for number, (name, sign) in enumerate(PAGES.items()):
            button = QPushButton(nav_symbol(sign, TEXT), name, checkable=True)
            button.setProperty("kind", "nav")
            button.setProperty("alert", False)
            button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            self.nav.addButton(button, number)
            column.addWidget(button)
        self.nav.idClicked.connect(self.pages.setCurrentIndex)
        column.addStretch(1)
        self.game_state = label("", "hint")
        self.version = label(f"Version {__version__}", "hint")
        column.addWidget(self.game_state)
        column.addWidget(self.version)
        return bar

    def _room(self) -> QSize:
        return self.screen().availableSize() * 0.94  # with room for the title bar

    def _use_sizes(self) -> None:
        """The style sheet knows nothing about the sizes that are set here."""
        size, room = self.settings.window_size, self._room()
        self.setStyleSheet(style(size))
        self.side.setFixedWidth(scaled(232, size))
        self.logo.setPixmap(app_icon().pixmap(scaled(28, size), scaled(28, size)))
        for button in self.nav.buttons():
            button.setIconSize(QSize(scaled(28, size), scaled(20, size)))
        for table in self.findChildren(QTableWidget):
            set_row_height(table, size)
        width, height = scaled(1080, max(size, 100)), scaled(660, max(size, 100))
        self.setMinimumSize(min(width, max(room.width(), 1080)), min(height, room.height()))
        self.controller.prices.set_size(self.settings.prices_size)

    def _step_size(self, steps: int) -> None:
        """One step larger or smaller, or back to normal."""
        place = SIZES.index(self.settings.window_size) + steps if steps else SIZES.index(100)
        self.window_size.setCurrentIndex(max(0, min(place, len(SIZES) - 1)))

    def open_page(self, name: str) -> None:
        number = list(PAGES).index(name)
        self.nav.button(number).setChecked(True)
        self.pages.setCurrentIndex(number)

    def refresh(self) -> None:
        self._show_data()
        self._show_settings()
        self._show_status()

    def showEvent(self, _event) -> None:  # noqa: N802 (Qt name)
        self.refresh()
        self._clock.start()

    def hideEvent(self, _event) -> None:  # noqa: N802
        self._clock.stop()

    def _data_changed(self) -> None:
        if self.isVisible():
            self._show_data()

    def _show_data(self) -> None:
        self._show_home()
        self._show_items()
        self._show_sales()
        self._show_payout()

    # Home

    def _home_page(self) -> QWidget:
        self.step_title, self.step_text = label("", "title"), label()
        self.setup_lines = [label(), label()]
        self.setup = card(*self.setup_lines, title="First steps")
        self.earned = {group: label("", "value") for group in GROUP_TITLES}
        self.unpaid = label("", "hint")
        sold = QHBoxLayout()
        sold.setSpacing(12)
        for group, title in GROUP_TITLES.items():
            name = label(title, "pill")
            name.setWordWrap(False)
            name.setStyleSheet(f"background: {COLOURS[group or 'UNKNOWN']}")
            more = [self.unpaid] if group == "GUILD" else []
            sold.addWidget(card(row(name), self.earned[group], *more), 1)
        self.summary = label("", "hint")
        self.reads = label(
            "One picture of the game window, once for each key that records or checks. Item text, once for each Ctrl+C "
            "while you record or check a tab, or up to 2 minutes later, if the mouse is over an item. In between, only "
            "which window is in front and where the mouse is. Pictures are not saved. Tabs, items, prices and sales "
            "are stored only on this PC.",
            "hint",
        )
        step = card(label("DO THIS NEXT", "hint"), self.step_title, self.step_text)
        step.setProperty("kind", "main card")
        inner = QWidget()
        column = QVBoxLayout(inner)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(12)
        column.addWidget(step)
        column.addWidget(self.setup)
        column.addLayout(sold)
        column.addWidget(self.summary)
        column.addWidget(card(self.reads, title="What this app reads"))
        column.addStretch(1)
        return _scrolling(inner)

    def _show_home(self) -> None:
        data, keys = self.store.data, self.settings.keys
        step, steps = next_step(data, keys), setup_steps(data, keys)
        self.step_title.setText(step.title)
        self.step_text.setText(step.text)
        for number, (line, part) in enumerate(zip(self.setup_lines, steps, strict=True), 1):
            line.setText(f"{'\u2713' if part.done else number}   {part.title}")
            line.setStyleSheet(f"color: {GREEN if part.done else TEXT}")
        self.setup.setVisible(not all(part.done for part in steps))
        for group, amounts in earnings(data).items():
            self.earned[group].setText(amounts_words(amounts, "\n") or "Nothing yet")
        unpaid = amounts_words(open_payout(data).total)
        self.unpaid.setText(f"Not paid out yet: {unpaid}" if unpaid else "")
        self.unpaid.setVisible(bool(unpaid))
        items = sum(i.state == "present" and i.item is not None for i in data.items)
        tabs = sum(t.checked_at is not None and not t.skipped for t in data.tabs)
        summary = f"Items recorded: {items}    Tabs: {tabs}    Sales that need a hover: {open_hovers(data)}"
        checked = f"    Sales last checked: {when(data.sales_checked_at)}" if data.sales_checked_at else ""
        self.summary.setText(summary + checked)

    # Items

    def _items_page(self) -> QWidget:
        self.tabs_table = make_table("Tab", "Items", "State", "Last look", wide=2, name="Merchant tabs")
        self.tabs_table.itemSelectionChanged.connect(self._choose_tab)
        self.skip = QPushButton("This tab does not exist any more", enabled=False)
        self.skip.clicked.connect(self._skip_tab)
        self.panel = PricePanel(self.store, searchable=True)
        self.panel.changed.connect(self._data_changed)
        return _page("Items", self.tabs_table, self.panel, stretch={1: 2, 2: 5}, beside=self.skip)

    def _show_items(self) -> None:
        data = self.store.data
        known, missing = {t.name: t for t in data.tabs}, incomplete_tabs(data)
        chosen = self._chosen_tab()
        self.tabs_table.blockSignals(True)
        names = all_names(set(known))
        self.tabs_table.setRowCount(len(names))
        for n, name in enumerate(names):
            tab = known.get(name)
            here = [i for i in data.items if tab and i.tab_id == tab.id and i.state == "present"]
            if tab and tab.skipped:
                state, colour = "does not exist", MUTED
            elif tab is None or tab.checked_at is None:
                state, colour = "not recorded yet", YELLOW
            elif name in missing:
                left = sum(i.item is None for i in here)
                state = f"not complete, {left} without details" if left else "not complete, record it again"
                colour = YELLOW
            else:
                state, colour = "complete", GREEN
            for column, text in enumerate((name, str(len(here)), state, when(tab.checked_at if tab else None))):
                self.tabs_table.setItem(n, column, _cell(text, colour if column == 2 else None))
            if name == chosen:
                self.tabs_table.selectRow(n)
        fit_columns(self.tabs_table)
        self.tabs_table.blockSignals(False)
        self.panel.refresh()

    def _chosen_tab(self) -> str | None:
        rows = self.tabs_table.selectionModel().selectedRows()
        return self.tabs_table.item(rows[0].row(), 0).text() if rows else None

    def _choose_tab(self) -> None:
        name = self._chosen_tab()
        tab = next((t for t in self.store.data.tabs if t.name == name), None)
        self.skip.setEnabled(name is not None and not (tab and tab.skipped))
        self.panel.tab_filter.setCurrentText(name or "All tabs")

    def _skip_tab(self) -> None:
        name = self._chosen_tab()
        question = f"Forget {name} and the items in it? Sales that were already found are kept."
        if any(t.name == name and t.checked_at for t in self.store.data.tabs) and not self._is_sure(name, question):
            return
        self.controller.skip(name)
        self.skip.setEnabled(False)
        self._data_changed()

    def _is_sure(self, title: str, question: str) -> bool:
        return QMessageBox.question(self, title, question) == QMessageBox.StandardButton.Yes

    # Sales

    def _sales_page(self) -> QWidget:
        self.sales_filter = QComboBox(accessibleName="Which sales to show")
        self.sales_filter.addItems(["All sales", "Needs a hover", "Solo", "Guild"])
        self.sales_search = QLineEdit(placeholderText="Search item", accessibleName="Search item", maximumWidth=320)
        self.sales_search.setClearButtonEnabled(True)
        self.sales_filter.currentTextChanged.connect(self._filter_sales)
        self.sales_search.textChanged.connect(self._filter_sales)
        self.sales_table = make_table("Item", "Sold for", "From", "Why", "First seen", wide=3, name="Sales")
        self.sales_table.setItemDelegateForColumn(2, Pills(self.sales_table))
        self.sales_hint = label("", "hint")
        self.copy_sales = QPushButton("Copy as table")
        self.copy_sales.setToolTip("Paste it into a spreadsheet")
        self.copy_sales.clicked.connect(self._copy_sales)
        parts = row(self.sales_filter, self.sales_search), self.sales_table, self.sales_hint
        return _page("Sales", *parts, stretch={2: 1}, beside=self.copy_sales)

    def _copy_sales(self) -> None:
        """The rows that are shown, with tabs between the cells, which every spreadsheet understands."""
        lines = [("Item", "Amount", "Currency", "From", "First seen", "Paid out")]
        for n, sale in enumerate(self.store.data.sales[: self.sales_table.rowCount()]):
            if not self.sales_table.isRowHidden(n):
                price = "", ""
                if sale.price:
                    price = f"{sale.price.amount.normalize():f}", currency_word(sale.price.currency)
                times = (f"{t.astimezone():%Y-%m-%d %H:%M}" if t else "" for t in (sale.first_seen, sale.paid_at))
                lines.append((sale.name, *price, sale.label, *times))
        QGuiApplication.clipboard().setText("\n".join("\t".join(line) for line in lines))
        self.sales_hint.setText(f"Copied {len(lines) - 1} sales. Paste them into a spreadsheet")

    def _show_sales(self) -> None:
        sales = self.store.data.sales
        self.sales_table.setRowCount(len(sales))
        for n, sale in enumerate(sales):
            name = f"{sale.name} ..." if sale.maybe_cut else sale.name
            source = f"{sale.label} \u2713" if sale.confirmed else sale.label
            texts = name, price_words(sale.price), source, sale.reason, when(sale.first_seen)
            for column, text in enumerate(texts):
                self.sales_table.setItem(n, column, _cell(text))
                self.sales_table.item(n, column).setToolTip(text)  # long ones are cut off
            cell = self.sales_table.item(n, 2)
            cell.setData(Qt.ItemDataRole.UserRole, COLOURS[sale.group or sale.label])
        fit_columns(self.sales_table)
        self._filter_sales()

    def _filter_sales(self) -> None:
        choice, search, shown = self.sales_filter.currentText(), self.sales_search.text().casefold(), 0
        for n, sale in enumerate(self.store.data.sales[: self.sales_table.rowCount()]):
            fits = {
                "Needs a hover": sale.label == HOVER and not sale.baseline,
                "Solo": sale.group == "SOLO",
                "Guild": sale.group == "GUILD",
            }.get(choice, True)
            fits = fits and search in sale.name.casefold()
            self.sales_table.setRowHidden(n, not fits)
            shown += fits
        if not self.store.data.sales:
            self.sales_hint.setText(
                f"No sales yet. Open Sales History in the game and press {self.settings.keys['check']}."
            )
        else:
            self.sales_hint.setText(f"{shown} of {len(self.store.data.sales)} sales, newest first")

    # Payout

    def _payout_page(self) -> QWidget:
        self.payout_total, self.payout_since = label("", "title"), label("", "hint")
        self.payout_notes, self.payout_split = label(), label()
        self.payout_notes.setStyleSheet(f"color: {YELLOW}")
        self.people = QSpinBox(minimum=1, maximum=99, accessibleName="Number of people who share")
        self.people.setValue(self.settings.people)
        self.people.valueChanged.connect(self._people_changed)
        self.with_items = QCheckBox("List every item")
        self.copy_report, self.pay = QPushButton("Copy report"), QPushButton("Mark as paid out ...")
        self.copy_report.clicked.connect(self._copy_report)
        self.pay.clicked.connect(self._pay)
        self.undo_pay = QPushButton("Undo last payout ...")
        self.undo_pay.clicked.connect(self._undo_pay)
        self.payout_tabs = make_table("Tab", "Sales", "Earned", wide=2, name="Guild tabs since the last payout")
        self.payout_history = make_table("Paid out", "Sales", "Amount", wide=2, name="Past payouts")
        split = row(QLabel("Split between"), self.people, self.payout_split, stretch=False)
        split.setStretch(2, 1)
        buttons = row(self.copy_report, self.with_items, self.pay)
        name = label("Guild money not paid out yet", "pill")
        name.setWordWrap(False)
        name.setStyleSheet(f"background: {COLOURS['GUILD']}")
        top = card(row(name), self.payout_total, self.payout_since, self.payout_notes, split, buttons)
        past = row(label("Past payouts", "heading"), self.undo_pay, stretch=False)
        past.setStretch(0, 1)
        inner = QWidget()
        column = QVBoxLayout(inner)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(10)
        for part, share in ((top, 0), (self.payout_tabs, 3), (past, 0), (self.payout_history, 2)):
            column.addWidget(part, share) if isinstance(part, QWidget) else column.addLayout(part)
        for table in (self.payout_tabs, self.payout_history):
            table.setMinimumHeight(170)
        return _page("Payout", _scrolling(inner), stretch={1: 1})

    def _show_payout(self) -> None:
        found, past = open_payout(self.store.data), past_payouts(self.store.data)
        self.payout_total.setText(amounts_words(found.total) or "Nothing to pay out")
        number = len(found.sales)
        since = f" since the payout of {when(past[0].time)}" if past else ""
        self.payout_since.setText(f"{number} {'sale' if number == 1 else 'sales'}{since}")
        self.payout_notes.setText("\n".join(found.notes))
        self.payout_notes.setVisible(bool(found.notes))
        for button in (self.copy_report, self.pay):
            button.setEnabled(bool(found.sales))
        self.undo_pay.setEnabled(bool(past))
        _fill(self.payout_tabs, [(tab, str(n), amounts_words(a)) for tab, (n, a) in found.tabs.items()])
        _fill(self.payout_history, [(when(p.time), str(p.count), amounts_words(p.total)) for p in past])
        self._show_split()

    def _show_split(self) -> None:
        total, people = open_payout(self.store.data).total, self.people.value()
        each, left = split_words(total, people)
        self.payout_split.setText((each + (f", {left} left over" if left else "")) if total and people > 1 else "")

    def _people_changed(self) -> None:
        self.settings.people = self.people.value()
        self.controller.settings_changed.emit()
        self._show_split()

    def _copy_report(self) -> None:
        text = report(open_payout(self.store.data), self.people.value(), self.with_items.isChecked())
        QGuiApplication.clipboard().setText(text)
        self.payout_since.setText("Report copied. Paste it into your chat")

    def _pay(self) -> None:
        shown = open_payout(self.store.data)
        question = (
            f"Mark {amounts_words(shown.total)} as paid out? The next payout then starts at zero. "
            "You pay in the game yourself."
        )
        if self._is_sure("Paid out", question):
            pay(shown, datetime.now().astimezone())
            self.store.save()
            self._data_changed()
            self._show_payout()

    def _undo_pay(self) -> None:
        last = past_payouts(self.store.data)[0]
        what = f"the payout of {when(last.time)}, {amounts_words(last.total)}"
        question = f"Take back {what}? Its guild sales count as not paid out again."
        if self._is_sure("Undo payout", question):
            undo(self.store.data)
            self.store.save()
            self._data_changed()
            self._show_payout()

    # Settings

    def _settings_page(self) -> QWidget:
        s = self.settings
        self.look_fields = {"red": LookFields("To record", s.red), "green": LookFields("Recorded", s.green)}
        self.grid_lines = QCheckBox("Show grid lines")
        self.label_seconds = QSpinBox(minimum=5, maximum=60, suffix=" seconds")
        self.bar_scale = QSpinBox(minimum=70, maximum=200, singleStep=5, suffix=" %")
        self.remind_hours = QSpinBox(minimum=0, maximum=72, suffix=" hours", specialValueText="Never")
        self.with_windows = QCheckBox("Start together with Windows")
        self.with_windows.clicked.connect(autostart.set_on)
        self.preview = Preview(s)
        self.key_fields, self.key_message = {}, label()
        self.key_message.hide()
        self.key_problems = {action: label() for action in BUTTONS}
        self.window_size, self.prices_size = QComboBox(), QComboBox()
        boxes = (
            (self.window_size, "Size of this window", SIZES),
            (self.prices_size, "Size of the price list", PRICES_SIZES),
        )
        for box, name, sizes in boxes:
            box.setAccessibleName(name)
            for size in sizes:
                box.addItem(f"{size} %" + (" (normal)" if size == 100 else ""), size)
            box.currentIndexChanged.connect(self._sizes_edited)
        looks, keys, more = QHBoxLayout(), QFormLayout(), QFormLayout()
        looks.setSpacing(24)
        for fields in self.look_fields.values():
            looks.addWidget(fields)
            fields.changed.connect(self._settings_edited)
        for action, (name, explanation) in BUTTONS.items():
            field = QKeySequenceEdit(QKeySequence(s.keys[action]), maximumSequenceLength=1)
            field.editingFinished.connect(lambda action=action: self._key_edited(action))
            field.setToolTip(explanation)
            self.key_fields[action] = field
            self.key_problems[action].setStyleSheet(f"color: {RED_TEXT}")
            self.key_problems[action].hide()
            both = QVBoxLayout()
            both.addWidget(field)
            both.addWidget(self.key_problems[action])
            for line in field.findChildren(QLineEdit):
                line.setAccessibleName(f"Key for {name}")
            keys.addRow(name, both)
        more.addRow("Size of this window", self.window_size)
        more.addRow("Size of the price list", self.prices_size)
        more.addRow("Size of the bar", self.bar_scale)
        more.addRow("Labels in Sales History stay for", self.label_seconds)
        more.addRow("Remind me to check sales after", self.remind_hours)
        more.addRow("", self.grid_lines)
        more.addRow("", self.with_windows)
        self.grid_lines.toggled.connect(self._settings_edited)
        self.label_seconds.valueChanged.connect(self._settings_edited)
        self.bar_scale.valueChanged.connect(self._settings_edited)
        self.remind_hours.valueChanged.connect(self._settings_edited)
        self.reset_look = QPushButton("Reset look")
        self.reset_look.clicked.connect(self._reset_look)
        self.reset_places = QPushButton("Reset window places")
        self.reset_places.clicked.connect(self._reset_places)
        self.reset_keys = QPushButton("Reset keys")
        self.reset_keys.clicked.connect(self._reset_keys)
        hint = label("Click a field and press the new key. The keys work only while the game is in front.", "hint")
        zoom = label("Ctrl +, Ctrl - and Ctrl 0 change this window too.", "hint")
        inner = QWidget()
        grid = QGridLayout(inner)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(12)
        grid.addWidget(card(hint, keys, self.key_message, row(self.reset_keys), title="Keys"), 0, 0)
        grid.addWidget(card(more, zoom, row(self.reset_places), title="Sizes, labels and start"), 0, 1)
        example = row(self.preview)
        example.addWidget(self.reset_look)
        grid.addWidget(card(example, looks, title="Look of items"), 1, 0, 1, 2)
        grid.setRowStretch(2, 1)
        for field in (*inner.findChildren(QSpinBox), *inner.findChildren(QComboBox)):
            field.installEventFilter(self)
        return _page("Settings", _scrolling(inner), stretch={1: 1})

    def eventFilter(self, _field, event) -> bool:  # noqa: N802 (Qt name)
        """The mouse wheel scrolls the page and never changes the setting under the mouse."""
        wheel = event.type() == QEvent.Type.Wheel
        if wheel:
            event.ignore()
        return wheel

    def _show_settings(self) -> None:
        s, self._filling = self.settings, True
        self.look_fields["red"].show_look(s.red)
        self.look_fields["green"].show_look(s.green)
        self.grid_lines.setChecked(s.grid_lines)
        self.label_seconds.setValue(s.label_seconds)
        self.bar_scale.setValue(s.bar_scale)
        self.remind_hours.setValue(s.remind_hours)
        self.window_size.setCurrentIndex(SIZES.index(s.window_size))
        self.prices_size.setCurrentIndex(PRICES_SIZES.index(s.prices_size))
        self.with_windows.setChecked(autostart.is_on())
        self._show_keys()
        self._filling = False
        self.preview.update()

    def _settings_edited(self) -> None:
        if self._filling:
            return
        s = self.settings
        s.red, s.green = self.look_fields["red"].look, self.look_fields["green"].look
        s.grid_lines, s.label_seconds = self.grid_lines.isChecked(), self.label_seconds.value()
        s.remind_hours = self.remind_hours.value()
        if self.sender() is self.bar_scale:  # the bar may have been resized with the mouse meanwhile
            self.controller.bar.set_scale(self.bar_scale.value())
        self._settings_changed()

    def _sizes_edited(self) -> None:
        if self._filling:
            return
        s = self.settings
        s.window_size, s.prices_size = self.window_size.currentData(), self.prices_size.currentData()
        self._use_sizes()
        self._show_data()  # the columns need other widths now
        self._settings_changed()

    def _settings_changed(self) -> None:
        self.preview.update()
        self.controller.overlay.update()
        self.controller.settings_changed.emit()

    def _key_edited(self, action: str) -> None:
        field = self.key_fields[action]
        keys = field.keySequence().toString(QKeySequence.SequenceFormat.PortableText)
        before = dict(self.settings.keys)
        if keys != before[action]:
            problem = self.change_key(action, keys)
            swapped = next((a for a, old in before.items() if a != action and self.settings.keys[a] != old), None)
            if swapped:
                name = BUTTONS[swapped][0]
                self._say_about_keys(f"Swapped: {name} is now {self.settings.keys[swapped]}", YELLOW)
            else:
                self._say_about_keys(problem, RED_TEXT)
            self._show_keys()

    def _say_about_keys(self, text: str, colour: str) -> None:
        self.key_message.setText(text)
        self.key_message.setStyleSheet(f"color: {colour}")
        self.key_message.setVisible(bool(text))

    def _show_keys(self) -> None:
        for action, field in self.key_fields.items():
            field.setKeySequence(QKeySequence(self.settings.keys[action]))

    def _reset_keys(self) -> None:
        self.settings.reset_keys()
        self._use_keys()
        self._say_about_keys("", RED_TEXT)
        self._show_keys()

    def _use_keys(self) -> None:
        for action, keys in self.settings.keys.items():
            self.controller.set_key_problem(action, "")
            self._rebind(action, keys)
        self._show_status()
        self._settings_changed()
        self._show_home()

    def change_key(self, action: str, keys: str) -> str:
        """Use another key. Returns what is wrong, or an empty text."""
        try:
            self.settings.set_key(action, keys)
        except ValueError as error:
            return f"{error}. Use F1 to F24, or Ctrl, Alt or Shift with a letter or digit"
        self._use_keys()
        return ""

    def _reset_look(self) -> None:
        self.settings.reset_look()
        self._show_settings()
        self._settings_changed()

    def _reset_places(self) -> None:
        self.controller.reset_places()
        self._show_settings()

    # Help

    def _help_page(self) -> QWidget:
        self.status_grid = QGridLayout()
        self.status_grid.setColumnStretch(2, 1)
        self.status_grid.setHorizontalSpacing(12)
        self.status_lines: list[tuple[QLabel, QLabel, QLabel]] = []
        open_log, open_folder = QPushButton("Open log"), QPushButton("Open data folder")
        open_log.clicked.connect(lambda: open_path(self._folder / "ledger.log"))
        open_folder.clicked.connect(lambda: open_path(self._folder))
        self.start_again = QPushButton("Set a new starting point ...")
        self.start_again.clicked.connect(self._start_again)
        self.new_league = QPushButton("New league ...")
        self.new_league.clicked.connect(self._new_league)
        inner = QWidget()
        column = QVBoxLayout(inner)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(12)
        column.addWidget(card(self.status_grid, row(open_log, open_folder), title="Is everything working?"))
        column.addWidget(self._calibration_card())
        column.addWidget(card(row(self.start_again, self.new_league), title="Start over"))
        column.addStretch(1)
        return _page("Help", _scrolling(inner), stretch={1: 1})

    def _show_status(self) -> None:
        health = self.controller.health
        lines = status(health)
        while len(self.status_lines) < len(lines):
            parts = label(), label(), label()
            parts[1].setWordWrap(False)
            for column, part in enumerate(parts):
                self.status_grid.addWidget(part, len(self.status_lines), column, Qt.AlignmentFlag.AlignTop)
            self.status_lines.append(parts)
        for (mark, name, text), line in zip(self.status_lines, lines, strict=True):
            mark.setText("\u2713" if line.ok else "\u2717")
            mark.setStyleSheet(f"color: {GREEN if line.ok else RED_TEXT}")
            name.setText(line.name)
            text.setText(line.text)
        for action, part in self.key_problems.items():
            part.setText(health.key_problems.get(action, ""))
            part.setVisible(bool(part.text()))
        found = health.game_found
        self.game_state.setText("\u25cf Game found" if found else "\u25cb Waiting for the game")
        self.game_state.setStyleSheet(f"color: {GREEN if found else MUTED}")
        # A game that is not running is no fault of the setup.
        alert = any(not line.ok and line.name != "Game" for line in lines)
        button = self.nav.button(list(PAGES).index("Help"))
        if button.property("alert") != alert:
            button.setProperty("alert", alert)
            button.setIcon(nav_symbol(PAGES["Help"], RED_TEXT if alert else TEXT))
            button.setToolTip("Something needs your attention" if alert else "")
            button.style().unpolish(button)
            button.style().polish(button)
        self._show_calibration()

    def _start_again(self) -> None:
        question = (
            "Treat all sales listed at the next check as old? Sales read so far are kept. "
            f"Press {self.settings.keys['check']} in Sales History before you close this app."
        )
        if self._is_sure("New starting point", question):
            self.controller.intake.start_again()

    def _new_league(self) -> None:
        question = "Put all tabs, items and sales aside and start empty? The old data stays in the data folder."
        unpaid = amounts_words(open_payout(self.store.data).total)
        if unpaid:
            question += f"\n\nGuild money not paid out yet: {unpaid}. Copy the report on the page Payout first."
        if self._is_sure("New league", question):
            self.controller.new_league()
            self.refresh()

    def _calibration_card(self) -> QWidget:
        self.calibration_text = label()
        self.calibrate_again = QPushButton("Calibrate again")
        self.calibrate_again.clicked.connect(self._calibrate_again)
        self.picker = CornerPicker()
        self.use_corners = QPushButton("Use these corners")
        self.use_corners.clicked.connect(self._use_corners)
        self._shown_picture: Image.Image | None = None
        self._calibration_shown = False
        buttons = row(self.calibrate_again, self.use_corners)
        return card(self.calibration_text, buttons, self.picker, title="Do the frames fit your items?")

    def _show_calibration(self) -> None:
        picture, problem = self.controller.failed_picture, self.controller.health.calibration_problem
        if self._calibration_shown and picture is self._shown_picture:
            return
        self.picker.setVisible(picture is not None)
        self.use_corners.setVisible(picture is not None)
        if picture is None:
            self.calibration_text.setText(
                "The app finds the slots by itself when you press a key in a merchant tab. If the frames do not fit, "
                "calibrate again."
            )
        else:
            self.picker.set_picture(picture)
            self.calibration_text.setText(
                f"{problem}. First try again with the mouse off the grid. If that does not help, drag the two corners "
                "of the yellow frame exactly onto the corners of the slots. Arrow keys move a corner by one pixel."
            )
        self._shown_picture, self._calibration_shown = picture, True

    def _calibrate_again(self) -> None:
        self.controller.calibrate_again()
        keys = self.settings.keys
        self.calibration_text.setText(f"Open a merchant tab in the game and press {keys['check']}.")

    def _use_corners(self) -> None:
        try:
            self.controller.calibrate_by_hand(self.picker.corners)
        except CalibrationError as error:
            self.calibration_text.setText(f"These corners do not fit: {error}")
            return
        self._show_calibration()
        self.calibration_text.setText("Done. Press a key in the merchant tab and check that the frames fit the items.")


def _page(title: str, *parts, stretch: dict[int, int], beside: QWidget | None = None) -> QWidget:
    """A page with its title. `stretch` names the parts that take the free room, the title is number 0."""
    page = QWidget()
    column = QVBoxLayout(page)
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(10)
    heading = QHBoxLayout()
    heading.addWidget(label(title, "title"), 1)
    if beside:
        heading.addWidget(beside)
    column.addLayout(heading)
    for part in parts:
        column.addWidget(part) if isinstance(part, QWidget) else column.addLayout(part)
    for number, share in stretch.items():
        column.setStretch(number, share)
    return page


def _scrolling(inner: QWidget) -> QScrollArea:
    area = QScrollArea(widgetResizable=True, frameShape=QFrame.Shape.NoFrame)
    area.setWidget(inner)
    return area


def _fill(table: QTableWidget, lines: list[tuple[str, ...]]) -> None:
    table.setRowCount(len(lines))
    for n, line in enumerate(lines):
        for column, text in enumerate(line):
            table.setItem(n, column, _cell(text))
    fit_columns(table)


def _cell(text: str, colour: str | None = None) -> QTableWidgetItem:
    cell = QTableWidgetItem(text)
    if colour:
        cell.setForeground(QColor(colour))
    return cell


def open_path(path: Path) -> None:
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
