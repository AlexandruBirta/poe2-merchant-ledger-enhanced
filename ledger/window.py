"""The price list beside the game, and the parts of the main window that are more than plain fields."""

from dataclasses import dataclass
from datetime import datetime

from PIL import Image
from PySide6.QtCore import QPointF, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QStyle,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ledger import APP_NAME, screens, tabs
from ledger.app import Health
from ledger.flow import GROUPS, View
from ledger.layout import EMPTY_SLOT, Layout, Rect
from ledger.overlay import Overlay
from ledger.prices import amounts_words, incomplete_tabs, price_list, price_words, sums
from ledger.settings import STYLES, Look, Settings
from ledger.store import Store
from ledger.tabs import GridItem
from ledger.theme import ROW, YELLOW, scaled, style

SETTLED_MS = 300  # a window counts as dragged when it has stopped moving for this long
PICTURE = Rect(0, 130, 900, 960)  # the part of the game where the merchant grid is


class _Cell(QTableWidgetItem):
    """A table cell that sorts by a value instead of its text."""

    def __init__(self, text: str, value):
        super().__init__(text)
        self._value = value

    def __lt__(self, other):
        return self._value < other._value


class Pills(QStyledItemDelegate):
    """Draws a cell like the labels over the game. The colour is in the cell's user data."""

    def paint(self, painter, option, index) -> None:
        self.initStyleOption(option, index)
        text, option.text = option.text, ""
        option.widget.style().drawControl(QStyle.ControlElement.CE_ItemViewItem, option, painter, option.widget)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        place = QRect(0, 0, option.fontMetrics.horizontalAdvance(text) + 20, option.fontMetrics.height() + 4)
        place.moveCenter(option.rect.center())
        place.moveLeft(option.rect.left() + 11)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(index.data(Qt.ItemDataRole.UserRole)))
        painter.drawRoundedRect(place, 5, 5)
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(place, Qt.AlignmentFlag.AlignCenter, text)
        painter.restore()

    def sizeHint(self, option, index) -> QSize:  # noqa: N802 (Qt name)
        size = super().sizeHint(option, index)
        return QSize(size.width() + 24, size.height())


def make_table(*titles: str, wide: int, name: str) -> QTableWidget:
    table = QTableWidget(0, len(titles), accessibleName=name)
    table.setHorizontalHeaderLabels(titles)
    table.verticalHeader().hide()
    table.verticalHeader().setDefaultSectionSize(ROW)
    table.setShowGrid(False)
    table.horizontalHeader().setHighlightSections(False)
    table.setAlternatingRowColors(True)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    header = table.horizontalHeader()
    header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    header.setSectionResizeMode(wide, QHeaderView.ResizeMode.Stretch)
    header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    return table


def set_row_height(table: QTableWidget, size: int) -> None:
    table.verticalHeader().setDefaultSectionSize(scaled(ROW, size))


def fit_columns(table: QTableWidget) -> None:
    """Once after filling. Measuring after every cell takes seconds for a few hundred items."""
    table.horizontalHeader().setResizeContentsPrecision(100)
    for column in range(table.columnCount()):
        if table.horizontalHeader().sectionResizeMode(column) != QHeaderView.ResizeMode.Stretch:
            table.resizeColumnToContents(column)


def when(time: datetime | None) -> str:
    return f"{time.astimezone():%d %b %H:%M}" if time else ""


def days_since(start: datetime | None, end: datetime) -> tuple[str, int]:
    """In words, and as a number for sorting."""
    if start is None:
        return "", -1
    days = max((end - start).days, 0)
    return ("today" if not days else "1 day" if days == 1 else f"{days} days"), days


class PricePanel(QWidget):
    """Recorded items with filters, sums and the stats of the chosen one."""

    changed = Signal()

    def __init__(self, store: Store, searchable: bool = False):
        """Searching needs the keyboard, which the list beside the game never takes."""
        super().__init__()
        self.store = store
        self.search = QLineEdit(placeholderText="Search item", accessibleName="Search item", maximumWidth=280)
        self.search.setClearButtonEnabled(True)
        self.search.setVisible(searchable)
        self.search.textChanged.connect(lambda: self._filter())
        self.notice = QLabel(wordWrap=True)
        self.notice.setStyleSheet(f"color: {YELLOW}")
        self.tab_filter = QComboBox(accessibleName="Tab")
        self.status_filter = QComboBox(accessibleName="Status")
        self.status_filter.addItems(["All statuses", "in tab", "sold?", "sold", "not sold"])
        self.table = make_table(
            "Tab", "Slot", "Item", "Price", "Status", "As of", "Listed", wide=2, name="Recorded items"
        )
        for column in (5, 6):
            self.table.setColumnHidden(column, not searchable)  # no room beside the game
        self.table.sortItems(0)
        self.sums = QLabel(wordWrap=True)
        self.stats = QLabel("Choose an item to see its stats", wordWrap=True, textFormat=Qt.TextFormat.PlainText)
        self.not_sold = QPushButton("Mark as not sold", enabled=False)
        for box in (self.tab_filter, self.status_filter):
            box.currentTextChanged.connect(self._filter)
        self.table.itemSelectionChanged.connect(self._choose)
        self.not_sold.clicked.connect(self._mark_not_sold)
        filters = QHBoxLayout()
        filters.addWidget(self.tab_filter)
        filters.addWidget(self.status_filter)
        filters.addWidget(self.search)
        filters.addStretch(1)
        filters.addWidget(self.not_sold)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.addWidget(self.notice)
        column.addLayout(filters)
        column.addWidget(self.table, 1)
        below = QHBoxLayout()
        for part in (self.stats, self.sums):
            below.addWidget(part, 1, Qt.AlignmentFlag.AlignTop)
        column.addLayout(below)
        self.refresh()

    def refresh(self) -> None:
        lines, missing = price_list(self.store.data), incomplete_tabs(self.store.data)
        now = datetime.now().astimezone()
        self.notice.setText(f"Not complete, prices may be missing: {', '.join(missing)}" if missing else "")
        self.notice.setVisible(bool(missing))
        choices = ["All tabs", *GROUPS, *dict.fromkeys(line.tab for line in lines)]
        if choices != [self.tab_filter.itemText(n) for n in range(self.tab_filter.count())]:
            chosen = self.tab_filter.currentText()
            self.tab_filter.clear()
            self.tab_filter.addItems(choices)
            self.tab_filter.setCurrentText(chosen)
        chosen = self._chosen_id()
        self.table.clearSelection()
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
                (when(line.seen), line.seen),
                days_since(line.listed, now if line.status == "in tab" else line.seen),
            )
            for column, (text, value) in enumerate(cells):
                self.table.setItem(n, column, _Cell(text, value))
            self.table.item(n, 2).setToolTip(line.name)  # long ones are cut off
            self.table.item(n, 0).setData(Qt.ItemDataRole.UserRole, line.item_id)
            if line.item_id == chosen:
                self.table.selectRow(n)
        fit_columns(self.table)
        self.table.setSortingEnabled(True)
        header = self.table.horizontalHeader()
        self.table.sortItems(header.sortIndicatorSection(), header.sortIndicatorOrder())
        self._filter()
        self.sums.setText("\n".join(self._sum_lines(lines)) or "No prices recorded yet")
        self._choose()

    def _sum_lines(self, lines) -> list[str]:
        """Solo and guild apart, and listed, assumed and confirmed apart."""
        result = []
        for (group, status), amounts in sums(lines).items():
            result.append(f"{group.title()}, {status}: {amounts_words(amounts)}")
        return sorted(result)

    def _filter(self) -> None:
        tab, status = self.tab_filter.currentText(), self.status_filter.currentText()
        for n in range(self.table.rowCount()):
            name = self.table.item(n, 0).text()
            fits = tab in ("", "All tabs", name, name.split()[0])
            fits &= status in ("All statuses", self.table.item(n, 4).text())
            fits &= self.search.text().casefold() in self.table.item(n, 2).text().casefold()
            self.table.setRowHidden(n, not fits)
            if not fits and self.table.item(n, 0).isSelected():
                self.table.clearSelection()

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
            row = self.table.selectionModel().selectedRows()[0].row()
            hidden = (("", 1), ("As of ", 5))  # columns without room beside the game
            more = [word + self.table.item(row, n).text() for word, n in hidden if self.table.isColumnHidden(n)]
            self.stats.setText("\n".join([*more, *(chosen.item.stats or ["This item has no stats"])]))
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
        self.setAttribute(Qt.WidgetAttribute.WA_AlwaysShowToolTips)  # the window is never the active one
        self.setObjectName("prices")
        self.setWindowTitle(f"Recorded prices - {APP_NAME}")
        self.setMinimumSize(420, 260)
        self.panel = PricePanel(store)
        column = QVBoxLayout(self)
        column.setContentsMargins(12, 10, 12, 10)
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

    def set_size(self, size: int) -> None:
        """Only the text and controls. The place stays, so nothing more of the game is covered. Names come first."""
        self.setStyleSheet(style(size))
        set_row_height(self.panel.table, size)
        self.panel.table.setColumnHidden(1, size > 100)
        self.refresh()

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
        StatusLine("Keys", not taken, f"{'. '.join(taken)}. Choose another in Settings" if taken else "All free"),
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
            f"{health.calibration_problem}. See below" if health.calibration_problem else "No problem",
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
        self.shape = QComboBox(accessibleName=f"Style: {title}")
        for name in STYLES:
            self.shape.addItem({"border": "Border", "fill": "Fill", "both": "Border and fill"}[name], name)
        self.colour = QPushButton()
        self.opacity = QSpinBox(minimum=0, maximum=100, suffix=" %")
        self.border = QSpinBox(minimum=1, maximum=8, suffix=" px")
        self.tick = QCheckBox("Show a tick")
        form = QFormLayout(self)
        form.setContentsMargins(0, 4, 0, 0)
        form.addRow("Style", self.shape)
        form.addRow("Colour", self.colour)
        form.addRow("Fill opacity", self.opacity)
        form.addRow("Border width", self.border)
        form.addRow("", self.tick)
        self.show_look(look)
        self.shape.currentIndexChanged.connect(self._change)
        self.colour.clicked.connect(self._pick_colour)
        self.opacity.valueChanged.connect(self._change)
        self.border.valueChanged.connect(self._change)
        self.tick.toggled.connect(self._change)

    def show_look(self, look: Look) -> None:
        self.blockSignals(True)
        self.shape.setCurrentIndex(STYLES.index(look.style))
        self.opacity.setValue(look.opacity)
        self.border.setValue(look.width)
        self.tick.setChecked(look.tick)
        self._show_colour(look.colour)
        self.look = look
        self.blockSignals(False)

    def _show_colour(self, colour: str) -> None:
        self.colour.setText(colour)
        picture = QPixmap(26, 20)  # with a gap before the text
        picture.fill(Qt.GlobalColor.transparent)
        painter = QPainter(picture)
        painter.fillRect(0, 0, 20, 20, QColor(colour))
        painter.end()
        self.colour.setIcon(picture)
        self.colour.setIconSize(picture.size())

    def _pick_colour(self) -> None:
        colour = QColorDialog.getColor(QColor(self.look.colour), self, self.title())
        if colour.isValid():
            self._show_colour(colour.name().upper())
            self._change()

    def _change(self) -> None:
        self.look = Look(
            self.shape.currentData(),
            self.colour.text(),
            self.opacity.value(),
            self.border.value(),
            self.tick.isChecked(),
        )
        self.changed.emit()
