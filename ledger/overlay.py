"""What is drawn over the game. Clicks go through it, and it never takes the keyboard."""

from dataclasses import dataclass, replace

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QWidget

from ledger import screens, tabs
from ledger.flow import View
from ledger.history import Row
from ledger.layout import Layout, Rect, to_window
from ledger.settings import Look, Settings
from ledger.tabs import GridItem
from ledger.theme import GREEN, RED, YELLOW
from ledger.win import GameWindow

COLOURS = {"GUILD": "#7B2FBE", "SOLO": "#237A33", "HOVER": "#8F5A0A", "UNKNOWN": "#8F5A0A"}
BAR_COLOURS = {"todo": RED, "current": YELLOW, "done": GREEN}
LABEL_END, LABEL_GAP, LABEL_HEIGHT = 1513, 12, 20
TAB_BAR_Y, TAB_BAR_HEIGHT = 173, 6
FINISHED_MS, SOLD_MS = 5_000, 15_000


@dataclass(frozen=True)
class Label:
    row: Row
    text: str
    group: str  # GUILD, SOLO, HOVER or UNKNOWN
    confirmed: bool


def label_position(row: Row, width: int) -> tuple[int, int]:
    """Right end of the name line, or of the price line if the name is long. Reference pixels."""
    fits = row.name_right + LABEL_GAP + width <= LABEL_END
    return LABEL_END - width, row.y if fits else row.price_y


def item_rect(item: GridItem) -> tuple[int, int, int, int]:
    x, y = tabs.GRID_X + item.col * tabs.PITCH, tabs.GRID_Y + item.row * tabs.PITCH
    return x, y, item.w * tabs.PITCH, item.h * tabs.PITCH


def slot_font(text: str, width: int) -> tuple[QFont, list[str]]:
    """The largest font that shows amount and currency on two lines of a slot."""
    lines = text.split(" ", 1)
    for size in range(round(width * 0.24), 0, -1):
        font = _font(size)
        if all(QFontMetrics(font).horizontalAdvance(line) <= width - 4 for line in lines):
            return font, lines
    return _font(1), lines


def contrast(front: str, back: str) -> float:
    """Contrast ratio after WCAG 2. Readable text needs 4.5."""

    def light(colour: str) -> float:
        parts = [int(colour[n : n + 2], 16) / 255 for n in (1, 3, 5)]
        parts = [p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4 for p in parts]
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]

    high, low = sorted((light(front), light(back)), reverse=True)
    return (high + 0.05) / (low + 0.05)


class Overlay(QWidget):
    def __init__(self, settings: Settings):
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool
        flags |= Qt.WindowType.WindowTransparentForInput | Qt.WindowType.WindowDoesNotAcceptFocus
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.settings = settings
        self.calibration: Layout | None = None
        self.view: View | None = None
        self.labels: list[Label] = []
        self._view_timer = self._timer(self._clear_view)
        self._label_timer = self._timer(self._clear_labels)

    def show_view(self, window: GameWindow, layout: Layout, view: View) -> None:
        """Grid, items, sold slots and tab bars. A finished tab disappears by itself."""
        self.view = view
        if view.red and view.running:
            self._view_timer.stop()
        else:
            self._view_timer.start(SOLD_MS if view.sold else FINISHED_MS)
        self._show(window, layout)

    def show_labels(self, window: GameWindow, layout: Layout, labels: list[Label]) -> None:
        self.labels = labels
        self._label_timer.start(self.settings.label_seconds * 1000)
        self._show(window, layout)

    def hide_bars(self) -> None:
        if self.view and self.view.bars:
            self.view = replace(self.view, bars=())
            self.update()

    def clear(self) -> None:
        self.view, self.labels = None, []
        self.hide()

    def paintEvent(self, _event) -> None:  # noqa: N802 (Qt name)
        painter = QPainter(self)
        self.draw(painter, self.devicePixelRatioF())
        painter.end()

    def draw(self, painter: QPainter, scaling: float) -> None:
        """Everything is placed in real pixels, so display scaling cannot shift or blur it."""
        if self.calibration is None:
            return
        painter.scale(1 / scaling, 1 / scaling)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.view:
            if self.settings.grid_lines and (self.view.red or self.view.green):
                self._draw_grid(painter)
            for item in self.view.red:
                self._draw_item(painter, item, self.settings.red)
            for item in self.view.green:
                self._draw_item(painter, item, self.settings.green)
            for slot in self.view.sold:
                self._draw_sold(painter, slot.place, slot.text)
            for bar in self.view.bars:
                place = self._rect(bar.x, TAB_BAR_Y, bar.right - bar.x, TAB_BAR_HEIGHT)
                painter.fillRect(place, QColor(BAR_COLOURS[bar.state]))
        for label in self.labels:
            self._draw_label(painter, label)

    def _timer(self, action) -> QTimer:
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.timeout.connect(action)
        return timer

    def _show(self, window: GameWindow, layout: Layout) -> None:
        self.calibration = layout
        screens.set_rect(self, Rect(window.x, window.y, window.width, window.height))
        self.show()
        self.update()

    def _clear_view(self) -> None:
        # The tab bars stay while there are more tabs to record.
        bars = self.view.bars if self.view and self.view.running else ()
        self.view = View("", bars=bars) if bars else None
        self._hide_if_empty()

    def _clear_labels(self) -> None:
        self.labels = []
        self._hide_if_empty()

    def _hide_if_empty(self) -> None:
        if self.view or self.labels:
            self.update()
        else:
            self.hide()

    def _rect(self, x: float, y: float, w: float, h: float) -> QRectF:
        left, top = to_window(self.calibration, x, y)
        right, bottom = to_window(self.calibration, x + w, y + h)
        return QRectF(left, top, right - left, bottom - top)

    def _size(self, reference: float) -> float:
        return reference * self.calibration.pitch / tabs.PITCH

    def _draw_grid(self, painter: QPainter) -> None:
        painter.setPen(QPen(QColor(255, 255, 255, 51), 1))
        area = tabs.CELLS * tabs.PITCH
        for n in range(tabs.CELLS + 1):
            down = self._rect(tabs.GRID_X + n * tabs.PITCH, tabs.GRID_Y, 0, area)
            across = self._rect(tabs.GRID_X, tabs.GRID_Y + n * tabs.PITCH, area, 0)
            painter.drawLine(down.topLeft(), down.bottomLeft())
            painter.drawLine(across.topLeft(), across.topRight())

    def _draw_item(self, painter: QPainter, item: GridItem, look: Look) -> None:
        place, colour = self._rect(*item_rect(item)), QColor(look.colour)
        if look.style != "border":
            fill = QColor(colour)
            fill.setAlphaF(look.opacity / 100)
            painter.fillRect(place, fill)
        if look.style != "fill":
            self._draw_border(painter, place, colour, look.width)
        if look.tick:
            size = self._size(16)
            box = QRectF(place.right() - size - 4, place.top() + 4, size, size)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(0, 0, 0, 190))
            painter.drawEllipse(box)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(colour, max(2, self._size(2))))
            draw_tick(painter, box)

    def _draw_border(self, painter: QPainter, place: QRectF, colour: QColor, width: int) -> None:
        line = max(1, round(self._size(width)))
        x, y, w, h = place.getRect()
        for side in ((x, y, w, line), (x, y + h - line, w, line), (x, y, line, h), (x + w - line, y, line, h)):
            painter.fillRect(QRectF(*side), colour)

    def _draw_sold(self, painter: QPainter, item: GridItem, text: str) -> None:
        place = self._rect(*item_rect(item))
        painter.fillRect(place, QColor(0, 0, 0, 200))
        self._draw_border(painter, place, QColor(YELLOW), 2)
        font, lines = slot_font(text, round(self._size(tabs.PITCH)))
        painter.setFont(font)
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(place, Qt.AlignmentFlag.AlignCenter, "\n".join(lines))

    def _draw_label(self, painter: QPainter, label: Label) -> None:
        text = f"{label.text} \u2713" if label.confirmed else label.text
        painter.setFont(_font(round(self._size(14))))
        scale = self.calibration.pitch / tabs.PITCH
        width = round(painter.fontMetrics().horizontalAdvance(text) / scale) + 14
        x, y = label_position(label.row, width)
        place = self._rect(x, y - 1, width, LABEL_HEIGHT)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(COLOURS[label.group]))
        painter.drawRoundedRect(place, self._size(4), self._size(4))
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(place, Qt.AlignmentFlag.AlignCenter, text)


def draw_tick(painter: QPainter, box: QRectF) -> None:
    x, y, w, h = box.getRect()
    painter.drawPolyline(
        [
            QRectF(x + w * 0.26, y + h * 0.52, 0, 0).topLeft(),
            QRectF(x + w * 0.44, y + h * 0.70, 0, 0).topLeft(),
            QRectF(x + w * 0.76, y + h * 0.32, 0, 0).topLeft(),
        ]
    )


def _font(pixels: int) -> QFont:
    font = QFont("Segoe UI")
    font.setPixelSize(max(1, pixels))
    font.setWeight(QFont.Weight.DemiBold)
    return font
