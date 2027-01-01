"""The price list beside the game and the main window with its pages."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QImage, QKeySequence, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QKeySequenceEdit,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ledger import APP_NAME, NOTICE, screens, tabs
from ledger.app import Controller, Health
from ledger.bar import BUTTONS
from ledger.flow import GROUPS, View, all_names
from ledger.items import Price
from ledger.layout import EMPTY_SLOT, CalibrationError, Layout, Rect
from ledger.overlay import Overlay
from ledger.prices import incomplete_tabs, price_list, sums
from ledger.settings import STYLES, Look, Settings
from ledger.store import Store
from ledger.tabs import GridItem
from ledger.theme import YELLOW

SETTLED_MS = 300  # a window counts as dragged when it has stopped moving for this long
PICTURE = Rect(0, 130, 900, 960)  # the part of the game where the merchant grid is


class _Cell(QTableWidgetItem):
    """A table cell that sorts by a value instead of its text."""

    def __init__(self, text: str, value):
        super().__init__(text)
        self._value = value

    def __lt__(self, other):
        return self._value < other._value


def price_words(price: Price | None) -> str:
    if price is None:
        return "no price"
    return f"{price.amount.normalize():f} {price.currency.removesuffix(' Orb').lower()}"


def _table(*titles: str, wide: int) -> QTableWidget:
    table = QTableWidget(0, len(titles))
    table.setHorizontalHeaderLabels(titles)
    table.verticalHeader().hide()
    table.setAlternatingRowColors(True)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    header = table.horizontalHeader()
    header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    header.setSectionResizeMode(wide, QHeaderView.ResizeMode.Stretch)
    header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    return table


def _fit_columns(table: QTableWidget) -> None:
    """Once after filling. Measuring after every cell takes seconds for a few hundred items."""
    table.horizontalHeader().setResizeContentsPrecision(100)
    table.resizeColumnsToContents()


def _when(time: datetime | None) -> str:
    return f"{time.astimezone():%d %b %H:%M}" if time else ""


class PricePanel(QWidget):
    """Recorded items with filters, sums and the stats of the chosen one."""

    changed = Signal()

    def __init__(self, store: Store):
        super().__init__()
        self.store = store
        self.notice = QLabel(wordWrap=True)
        self.notice.setStyleSheet(f"color: {YELLOW}")
        self.tab_filter, self.status_filter = QComboBox(), QComboBox()
        self.status_filter.addItems(["All statuses", "in tab", "sold?", "sold", "not sold"])
        self.table = _table("Tab", "Slot", "Item", "Price", "Status", "As of", wide=2)
        self.sums = QLabel(wordWrap=True)
        self.stats = QLabel("Choose an item to see its stats", wordWrap=True)
        self.not_sold = QPushButton("Mark as not sold", enabled=False)
        for box in (self.tab_filter, self.status_filter):
            box.currentTextChanged.connect(self._filter)
        self.table.itemSelectionChanged.connect(self._choose)
        self.not_sold.clicked.connect(self._mark_not_sold)
        filters = QHBoxLayout()
        filters.addWidget(self.tab_filter)
        filters.addWidget(self.status_filter)
        filters.addStretch(1)
        filters.addWidget(self.not_sold)
        column = QVBoxLayout(self)
        column.addWidget(self.notice)
        column.addLayout(filters)
        column.addWidget(self.table, 1)
        column.addWidget(self.stats)
        column.addWidget(self.sums)
        self.refresh()

    def refresh(self) -> None:
        lines, missing = price_list(self.store.data), incomplete_tabs(self.store.data)
        self.notice.setText(f"Not complete, prices may be missing: {', '.join(missing)}" if missing else "")
        self.notice.setVisible(bool(missing))
        choices = ["All tabs", *GROUPS, *dict.fromkeys(line.tab for line in lines)]
        if choices != [self.tab_filter.itemText(n) for n in range(self.tab_filter.count())]:
            chosen = self.tab_filter.currentText()
            self.tab_filter.clear()
            self.tab_filter.addItems(choices)
            self.tab_filter.setCurrentText(chosen)
        chosen = self._chosen_id()
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(lines))
        for n, line in enumerate(lines):
            price = (line.price.currency, line.price.amount) if line.price else ("", 0)
            cells = (
                (line.tab, n),
                (line.place, n),
                (line.name, line.name),
                (price_words(line.price), price),
                (line.status, line.status),
                (_when(line.seen), line.seen),
            )
            for column, (text, value) in enumerate(cells):
                self.table.setItem(n, column, _Cell(text, value))
            self.table.item(n, 0).setData(Qt.ItemDataRole.UserRole, line.item_id)
            if line.item_id == chosen:
                self.table.selectRow(n)
        _fit_columns(self.table)
        self.table.setSortingEnabled(True)
        self.table.sortItems(0)
        self._filter()
        self.sums.setText("\n".join(self._sum_lines(lines)) or "No prices recorded yet")
        self._choose()

    def _sum_lines(self, lines) -> list[str]:
        """Solo and guild apart, and listed, assumed and confirmed apart."""
        result = []
        for (group, status), amounts in sums(lines).items():
            parts = ", ".join(price_words(Price(amount, currency)) for currency, amount in amounts.items())
            result.append(f"{group.title()}, {status}: {parts}")
        return sorted(result)

    def _filter(self) -> None:
        tab, status = self.tab_filter.currentText(), self.status_filter.currentText()
        for n in range(self.table.rowCount()):
            name = self.table.item(n, 0).text()
            fits = tab in ("", "All tabs", name, name.split()[0])
            fits &= status in ("All statuses", self.table.item(n, 4).text())
            self.table.setRowHidden(n, not fits)

    def _chosen_id(self) -> int | None:
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        return self.table.item(rows[0].row(), 0).data(Qt.ItemDataRole.UserRole) if rows else None

    def _chosen(self):
        number = self._chosen_id()
        return next((i for i in self.store.data.items if i.id == number), None) if number is not None else None

    def _choose(self) -> None:
        chosen = self._chosen()
        self.not_sold.setEnabled(chosen is not None and chosen.state == "gone")
        if chosen:
            self.stats.setText("\n".join(chosen.item.stats) or "This item has no stats")
        else:
            self.stats.setText("Choose an item to see its stats")

    def _mark_not_sold(self) -> None:
        chosen = self._chosen()
        if chosen and chosen.state == "gone":
            chosen.state = "not_sold"
            self.store.save()
            self.refresh()
            self.changed.emit()


class PricesWindow(QWidget):
    """The price list. It never takes the keyboard from the game and can stand on any monitor."""

    moved = Signal(object)  # Rect, after the user dragged or resized it

    def __init__(self, store: Store):
        flags = Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setObjectName("prices")
        self.setWindowTitle(f"Recorded prices - {APP_NAME}")
        self.setMinimumSize(420, 260)
        self.panel = PricePanel(store)
        column = QVBoxLayout(self)
        column.setContentsMargins(4, 4, 4, 4)
        column.addWidget(self.panel)
        self.is_open = False
        self._known: Rect | None = None
        self._settled = QTimer(self, interval=SETTLED_MS, singleShot=True)
        self._settled.timeout.connect(self._report_place)

    def open_at(self, rect: Rect) -> None:
        self.is_open = True
        screens.set_rect(self, rect)
        self.show()
        # The title bar belongs to the window, so its height is taken from the content.
        frame = self.geometry().top() - self.frameGeometry().top()
        if frame:
            self.setGeometry(self.geometry().adjusted(0, frame, 0, 0))
        self.raise_()
        self._known = self.rect_on_screen()

    def close_list(self) -> None:
        self.is_open = False
        self.hide()

    def set_away(self, away: bool) -> None:
        """Hide together with the game without closing."""
        self.setVisible(self.is_open and not away)

    def refresh(self) -> None:
        self.panel.refresh()

    def rect_on_screen(self) -> Rect:
        rect = screens.get_rect(self)
        frame = round((self.geometry().top() - self.frameGeometry().top()) * self.devicePixelRatioF())
        return Rect(rect.x, rect.y - frame, rect.w, rect.h + frame)

    def moveEvent(self, _event) -> None:  # noqa: N802 (Qt name)
        self._settled.start()

    def resizeEvent(self, _event) -> None:  # noqa: N802
        self._settled.start()

    def closeEvent(self, _event) -> None:  # noqa: N802
        self.is_open = False

    def _report_place(self) -> None:
        if self.isVisible() and self.rect_on_screen() != self._known:
            self._known = self.rect_on_screen()
            self.moved.emit(self._known)


@dataclass(frozen=True)
class StatusLine:
    name: str
    ok: bool
    text: str


def status(health: Health) -> list[StatusLine]:
    """What works, and what to do about everything that does not."""
    taken = [text for text in health.key_problems.values() if text]
    return [
        StatusLine(
            "Game",
            health.game_found,
            "Found" if health.game_found else "Not seen yet. Set the game to Windowed Fullscreen and click into it",
        ),
        StatusLine("Keys", not taken, f"{'. '.join(taken)}. Choose another in Look and keys" if taken else "All free"),
        StatusLine(
            "Text recognition",
            health.ocr_ok,
            "English is installed"
            if health.ocr_ok
            else "Add English in Windows Settings > Time & language > Language & region, then start this app again",
        ),
        StatusLine(
            "Calibration",
            health.calibration_problem is None,
            f"{health.calibration_problem}. See the Calibration page" if health.calibration_problem else "No problem",
        ),
        StatusLine(
            "Last problem",
            health.problem is None,
            f"{health.problem}. Press the key again. If it stays, check that the disk is not full, then open the log"
            if health.problem
            else "None",
        ),
        StatusLine("Last key", True, health.last_key or "None yet"),
        StatusLine(
            "Last Ctrl+C",
            health.copy_ok,
            (health.last_copy or "None yet")
            + ("" if health.copy_ok else ". If modifier details are missing, try Ctrl+Alt+C"),
        ),
    ]


class CornerPicker(QWidget):
    """The failed picture with two corners to drag. Arrow keys move the last one by one pixel."""

    def __init__(self):
        super().__init__()
        self.setMinimumSize(440, 470)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.corners = (0, 0, 0, 0)
        self._picture: QPixmap | None = None
        self._chosen = 0
        self._size = (2560, 1440)

    def set_picture(self, picture: Image.Image) -> None:
        raw = picture.convert("RGB").tobytes()
        image = QImage(raw, picture.width, picture.height, picture.width * 3, QImage.Format.Format_RGB888)
        self._picture, self._size = QPixmap.fromImage(image.copy()), picture.size
        scale, size = picture.height / 1440, tabs.CELLS * tabs.PITCH
        edges = tabs.GRID_X, tabs.GRID_Y, tabs.GRID_X + size, tabs.GRID_Y + size
        self.corners = tuple(round(edge * scale) for edge in edges)
        self.update()

    def to_widget(self, x: float, y: float) -> QPointF:
        part, scale = self._part(), self._scale()
        return QPointF((x - part.x()) * scale, (y - part.y()) * scale)

    def _part(self) -> QRect:
        scale = self._size[1] / 1440
        return QRect(*(round(v * scale) for v in (PICTURE.x, PICTURE.y, PICTURE.w, PICTURE.h)))

    def _scale(self) -> float:
        return min(self.width() / self._part().width(), self.height() / self._part().height())

    def paintEvent(self, _event) -> None:  # noqa: N802 (Qt name)
        if self._picture is None:
            return
        painter, part, scale = QPainter(self), self._part(), self._scale()
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawPixmap(QRectF(0, 0, part.width() * scale, part.height() * scale), self._picture, QRectF(part))
        x1, y1, x2, y2 = self.corners
        painter.setPen(QPen(QColor(YELLOW), 1))
        painter.drawRect(QRectF(self.to_widget(x1, y1), self.to_widget(x2, y2)))
        # A magnifying glass for the corner being moved, in the free middle of the grid.
        x, y = self.corners[self._chosen : self._chosen + 2]
        glass = QRectF(part.width() * scale / 2 - 80, part.height() * scale / 2 - 80, 160, 160)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        painter.drawPixmap(glass, self._picture, QRectF(x - 10, y - 10, 20, 20))
        painter.drawRect(glass)
        painter.drawLine(QPointF(glass.center().x(), glass.top()), QPointF(glass.center().x(), glass.bottom()))
        painter.drawLine(QPointF(glass.left(), glass.center().y()), QPointF(glass.right(), glass.center().y()))

    def mousePressEvent(self, event) -> None:  # noqa: N802
        x1, y1, x2, y2 = self.corners
        first, second = (event.position() - self.to_widget(x, y) for x, y in ((x1, y1), (x2, y2)))
        self._chosen = 0 if first.manhattanLength() <= second.manhattanLength() else 2

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        part, scale = self._part(), self._scale()
        self._set(round(event.position().x() / scale + part.x()), round(event.position().y() / scale + part.y()))

    def keyPressEvent(self, event) -> None:  # noqa: N802
        steps = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0), Qt.Key.Key_Up: (0, -1), Qt.Key.Key_Down: (0, 1)}
        if event.key() not in steps:
            super().keyPressEvent(event)
            return
        dx, dy = steps[event.key()]
        self._set(self.corners[self._chosen] + dx, self.corners[self._chosen + 1] + dy)

    def _set(self, x: int, y: int) -> None:
        corners = list(self.corners)
        corners[self._chosen : self._chosen + 2] = x, y
        self.corners = tuple(corners)
        self.update()


class Preview(QWidget):
    """Three slots drawn exactly as over the game."""

    def __init__(self, settings: Settings):
        super().__init__()
        self.setFixedSize(3 * tabs.PITCH, tabs.PITCH)
        self._slot = QPixmap(str(EMPTY_SLOT))
        self._overlay = Overlay(settings)
        self._overlay.calibration = Layout(self.width(), self.height(), 0, 0, tabs.PITCH, b"")
        self._overlay.view = View("", red=(GridItem(0, 0, 1, 1, b""),), green=(GridItem(1, 0, 1, 1, b""),))

    def paintEvent(self, _event) -> None:  # noqa: N802 (Qt name)
        painter = QPainter(self)
        painter.drawTiledPixmap(self.rect(), self._slot)
        self._overlay.draw(painter, 1.0)
        painter.end()


class LookFields(QGroupBox):
    """Style, colour, opacity, width and tick of one state."""

    changed = Signal()

    def __init__(self, title: str, look: Look):
        super().__init__(title)
        self.style = QComboBox()
        for name in STYLES:
            self.style.addItem({"border": "Border", "fill": "Fill", "both": "Border and fill"}[name], name)
        self.colour = QPushButton()
        self.opacity = QSpinBox(minimum=0, maximum=100, suffix=" %")
        self.border = QSpinBox(minimum=1, maximum=8, suffix=" px")
        self.tick = QCheckBox("Show a tick")
        form = QFormLayout(self)
        form.addRow("Style", self.style)
        form.addRow("Colour", self.colour)
        form.addRow("Fill opacity", self.opacity)
        form.addRow("Border width", self.border)
        form.addRow("", self.tick)
        self.show_look(look)
        self.style.currentIndexChanged.connect(self._change)
        self.colour.clicked.connect(self._pick_colour)
        self.opacity.valueChanged.connect(self._change)
        self.border.valueChanged.connect(self._change)
        self.tick.toggled.connect(self._change)

    def show_look(self, look: Look) -> None:
        self.look = look
        self.blockSignals(True)
        self.style.setCurrentIndex(STYLES.index(look.style))
        self.opacity.setValue(look.opacity)
        self.border.setValue(look.width)
        self.tick.setChecked(look.tick)
        self._show_colour(look.colour)
        self.look = look
        self.blockSignals(False)

    def _show_colour(self, colour: str) -> None:
        self.colour.setText(colour)
        picture = QPixmap(16, 16)
        picture.fill(QColor(colour))
        self.colour.setIcon(picture)

    def _pick_colour(self) -> None:
        colour = QColorDialog.getColor(QColor(self.look.colour), self, self.title())
        if colour.isValid():
            self._show_colour(colour.name().upper())
            self._change()

    def _change(self) -> None:
        self.look = Look(
            self.style.currentData(),
            self.colour.text(),
            self.opacity.value(),
            self.border.value(),
            self.tick.isChecked(),
        )
        self.changed.emit()


class MainWindow(QMainWindow):
    def __init__(self, controller: Controller, rebind: Callable[[str, str], bool], folder: Path):
        super().__init__()
        self.controller, self.store, self.settings = controller, controller.store, controller.settings
        self._rebind, self._folder = rebind, folder
        self._filling = False
        self.setWindowTitle(APP_NAME)
        self.resize(980, 760)
        self.steps_label = QLabel(wordWrap=True)
        self.notice = QLabel(NOTICE, wordWrap=True)
        self.pages = QTabWidget()
        self.pages.addTab(self._tabs_page(), "Tabs")
        self.pages.addTab(self._sales_page(), "Sales")
        self.pages.addTab(self._look_page(), "Look and keys")
        self.pages.addTab(self._calibration_page(), "Calibration")
        self.pages.addTab(self._status_page(), "Status")
        page = QWidget(objectName="page")
        column = QVBoxLayout(page)
        column.addWidget(self.steps_label)
        column.addWidget(self.pages, 1)
        column.addWidget(self.notice)
        self.setCentralWidget(page)
        self._clock = QTimer(self, interval=1000)
        self._clock.timeout.connect(self._show_status)
        controller.data_changed.connect(self._data_changed)

    def refresh(self) -> None:
        self._show_steps()
        self._show_tabs()
        self._show_sales()
        self._show_settings()
        self._show_status()

    def showEvent(self, _event) -> None:  # noqa: N802 (Qt name)
        self.refresh()
        self._clock.start()

    def hideEvent(self, _event) -> None:  # noqa: N802
        self._clock.stop()

    def _data_changed(self) -> None:
        if self.isVisible():
            self._show_steps()
            self._show_tabs()
            self._show_sales()

    def steps(self) -> list[tuple[bool, str]]:
        """What to do at the first start."""
        data, keys = self.store.data, self.settings.keys
        read = [t for t in data.tabs if t.checked_at]
        return [
            (
                bool(read),
                "Set the game to Windowed Fullscreen and name your merchant tabs Solo 1, Solo 2, Guild 1, ...",
            ),
            (bool(data.sales), f"Open Sales History in the game and press {keys['check']} once. This sets the start"),
            (bool(read) and not incomplete_tabs(data), self._record_step(keys["record_all"])),
        ]

    def _record_step(self, key: str) -> str:
        return (
            f"Open each merchant tab, press {key}, then hover over each red item and press Ctrl+C until all are green"
        )

    def _show_steps(self) -> None:
        steps = self.steps()
        self.steps_label.setText(
            "First steps\n"
            + "\n".join(f"{'\u2713' if done else str(n)}   {text}" for n, (done, text) in enumerate(steps, 1))
        )
        self.steps_label.setVisible(not all(done for done, _ in steps))

    # Tabs

    def _tabs_page(self) -> QWidget:
        self.tabs_table = _table("Tab", "Items", "State", "Last look", wide=2)
        self.tabs_table.itemSelectionChanged.connect(self._choose_tab)
        self.skip = QPushButton("This tab does not exist any more", enabled=False)
        self.skip.clicked.connect(self._skip_tab)
        self.new_league = QPushButton("New league ...")
        self.new_league.clicked.connect(self._new_league)
        self.panel = PricePanel(self.store)
        self.panel.changed.connect(self._data_changed)
        buttons = QHBoxLayout()
        buttons.addWidget(self.skip)
        buttons.addStretch(1)
        buttons.addWidget(self.new_league)
        page = QWidget()
        column = QVBoxLayout(page)
        column.addWidget(self.tabs_table, 2)
        column.addLayout(buttons)
        column.addWidget(self.panel, 3)
        return page

    def _show_tabs(self) -> None:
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
                state = "does not exist"
            elif tab is None or tab.checked_at is None:
                state = "not recorded yet"
            elif name in missing:
                left = sum(i.item is None for i in here)
                state = f"not complete, {left} without details" if left else "not complete, record it again"
            else:
                state = "complete"
            for column, text in enumerate((name, str(len(here)), state, _when(tab.checked_at if tab else None))):
                self.tabs_table.setItem(n, column, QTableWidgetItem(text))
            if name == chosen:
                self.tabs_table.selectRow(n)
        _fit_columns(self.tabs_table)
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
        self.controller.flow.skip(name)
        self.skip.setEnabled(False)
        self._data_changed()

    def _new_league(self) -> None:
        question = "Put all tabs, items and sales aside and start empty? The old data stays in the data folder."
        if self._is_sure("New league", question):
            self.controller.new_league()
            self.refresh()

    def _is_sure(self, title: str, question: str) -> bool:
        return QMessageBox.question(self, title, question) == QMessageBox.StandardButton.Yes

    # Sales

    def _sales_page(self) -> QWidget:
        self.sales_table = _table("Item", "Sold for", "From", "Why", "First seen", wide=3)
        self.start_again = QPushButton("Set a new starting point ...")
        self.start_again.clicked.connect(self._start_again)
        page = QWidget()
        column = QVBoxLayout(page)
        column.addWidget(QLabel("All sales the app has read, newest first", wordWrap=True))
        column.addWidget(self.sales_table, 1)
        column.addWidget(self.start_again, 0, Qt.AlignmentFlag.AlignLeft)
        return page

    def _show_sales(self) -> None:
        sales = self.store.data.sales
        self.sales_table.setRowCount(len(sales))
        for n, sale in enumerate(sales):
            name = f"{sale.name} ..." if sale.maybe_cut else sale.name
            label = f"{sale.label} \u2713" if sale.confirmed else sale.label
            texts = name, price_words(sale.price), label, sale.reason, _when(sale.first_seen)
            for column, text in enumerate(texts):
                self.sales_table.setItem(n, column, QTableWidgetItem(text))
        _fit_columns(self.sales_table)

    def _start_again(self) -> None:
        question = "Treat all sales listed at the next check as old? Sales read so far are kept."
        if self._is_sure("New starting point", question):
            self.controller.intake.start_again(datetime.now().astimezone())

    # Look and keys

    def _look_page(self) -> QWidget:
        s = self.settings
        self.look_fields = {"red": LookFields("To record", s.red), "green": LookFields("Recorded", s.green)}
        self.grid_lines = QCheckBox("Show grid lines")
        self.label_seconds = QSpinBox(minimum=5, maximum=60, suffix=" seconds")
        self.bar_scale = QSpinBox(minimum=70, maximum=200, singleStep=5, suffix=" %")
        self.preview = Preview(s)
        self.key_fields, self.key_message = {}, QLabel(wordWrap=True)
        self.key_message.setStyleSheet("color: #FF8787")
        looks, keys, more, lower = QHBoxLayout(), QFormLayout(), QFormLayout(), QHBoxLayout()
        for fields in self.look_fields.values():
            looks.addWidget(fields)
            fields.changed.connect(self._settings_edited)
        for action, (_, text) in BUTTONS.items():
            field = QKeySequenceEdit(QKeySequence(s.keys[action]), maximumSequenceLength=1)
            field.editingFinished.connect(lambda action=action: self._key_edited(action))
            self.key_fields[action] = field
            keys.addRow(text.split(":")[0], field)
        more.addRow("", self.grid_lines)
        more.addRow("Labels in Sales History stay for", self.label_seconds)
        more.addRow("Size of the bar", self.bar_scale)
        self.grid_lines.toggled.connect(self._settings_edited)
        self.label_seconds.valueChanged.connect(self._settings_edited)
        self.bar_scale.valueChanged.connect(self._settings_edited)
        self.reset_look = QPushButton("Reset look to defaults")
        self.reset_look.clicked.connect(self._reset_look)
        self.reset_places = QPushButton("Reset window places")
        self.reset_places.clicked.connect(self._reset_places)
        buttons = QHBoxLayout()
        buttons.addWidget(self.reset_look)
        buttons.addWidget(self.reset_places)
        buttons.addStretch(1)
        page = QWidget()
        column = QVBoxLayout(page)
        column.addWidget(self.preview)
        column.addLayout(looks)
        lower.addLayout(keys, 1)
        lower.addLayout(more, 1)
        column.addLayout(lower)
        column.addWidget(self.key_message)
        column.addLayout(buttons)
        column.addStretch(1)
        return page

    def _show_settings(self) -> None:
        s, self._filling = self.settings, True
        self.look_fields["red"].show_look(s.red)
        self.look_fields["green"].show_look(s.green)
        self.grid_lines.setChecked(s.grid_lines)
        self.label_seconds.setValue(s.label_seconds)
        self.bar_scale.setValue(s.bar_scale)
        for action, field in self.key_fields.items():
            field.setKeySequence(QKeySequence(s.keys[action]))
        self._filling = False
        self.preview.update()

    def _settings_edited(self) -> None:
        if self._filling:
            return
        s = self.settings
        s.red, s.green = self.look_fields["red"].look, self.look_fields["green"].look
        s.grid_lines, s.label_seconds = self.grid_lines.isChecked(), self.label_seconds.value()
        if s.bar_scale != self.bar_scale.value():
            self.controller.bar.set_scale(self.bar_scale.value())
        self._settings_changed()

    def _settings_changed(self) -> None:
        self.preview.update()
        self.controller.overlay.update()
        self.controller.settings_changed.emit()

    def _key_edited(self, action: str) -> None:
        field = self.key_fields[action]
        keys = field.keySequence().toString(QKeySequence.SequenceFormat.PortableText)
        if keys != self.settings.keys[action]:
            self.key_message.setText(self.change_key(action, keys))
            field.setKeySequence(QKeySequence(self.settings.keys[action]))

    def change_key(self, action: str, keys: str) -> str:
        """Use another key. Returns what is wrong, or an empty text."""
        try:
            self.settings.set_key(action, keys)
        except ValueError as error:
            return f"{error}. Use F1 to F24, or Ctrl, Alt or Shift with a letter or digit"
        self._rebind(action, keys)
        self.controller.bar.set_key_problem(action, "")
        self._settings_changed()
        return ""

    def _reset_look(self) -> None:
        self.settings.reset_look()
        self._show_settings()
        self._settings_changed()

    def _reset_places(self) -> None:
        self.controller.reset_places()
        self._show_settings()

    # Calibration

    def _calibration_page(self) -> QWidget:
        self.calibration_text = QLabel(wordWrap=True)
        self.calibrate_again = QPushButton("Calibrate again")
        self.calibrate_again.clicked.connect(self._calibrate_again)
        self.picker = CornerPicker()
        self.use_corners = QPushButton("Use these corners")
        self.use_corners.clicked.connect(self._use_corners)
        self._shown_picture: Image.Image | None = None
        buttons = QHBoxLayout()
        buttons.addWidget(self.calibrate_again)
        buttons.addWidget(self.use_corners)
        buttons.addStretch(1)
        page = QWidget()
        column = QVBoxLayout(page)
        column.addWidget(self.calibration_text)
        column.addLayout(buttons)
        column.addWidget(self.picker, 1)
        column.addStretch(0)
        return page

    def _show_calibration(self) -> None:
        picture, problem = self.controller.failed_picture, self.controller.health.calibration_problem
        self.picker.setVisible(picture is not None)
        self.use_corners.setVisible(picture is not None)
        if picture is None:
            self.calibration_text.setText("The app finds the grid by itself when you press a key in a merchant tab.")
        elif picture is not self._shown_picture:
            self.picker.set_picture(picture)
            self.calibration_text.setText(
                f"{problem}. First try again with the mouse off the grid. If that does not help, drag the two corners "
                "of the yellow frame exactly onto the corners of the slots. Arrow keys move a corner by one pixel."
            )
        self._shown_picture = picture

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

    # Status

    def _status_page(self) -> QWidget:
        self.status_text = QLabel(wordWrap=True, textFormat=Qt.TextFormat.RichText)
        self.status_text.setAlignment(Qt.AlignmentFlag.AlignTop)
        open_log, open_folder = QPushButton("Open log"), QPushButton("Open data folder")
        open_log.clicked.connect(lambda: open_path(self._folder / "ledger.log"))
        open_folder.clicked.connect(lambda: open_path(self._folder))
        buttons = QHBoxLayout()
        buttons.addWidget(open_log)
        buttons.addWidget(open_folder)
        buttons.addStretch(1)
        page = QWidget()
        column = QVBoxLayout(page)
        column.addWidget(self.status_text)
        column.addLayout(buttons)
        column.addStretch(1)
        return page

    def _show_status(self) -> None:
        rows = (
            f"<tr><td style='padding:6px; color:{'#40C057' if line.ok else '#FF8787'}'>"
            f"{'\u2713' if line.ok else '\u2717'}</td><td style='padding:6px'><b>{line.name}</b></td>"
            f"<td style='padding:6px'>{line.text}</td></tr>"
            for line in status(self.controller.health)
        )
        self.status_text.setText(f"<table>{''.join(rows)}</table>")
        self._show_calibration()


def open_path(path: Path) -> None:
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
