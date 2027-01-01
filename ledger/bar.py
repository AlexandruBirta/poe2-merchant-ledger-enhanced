"""The small bar: five buttons, progress and messages. It never takes the keyboard from the game."""

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetrics, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QToolButton, QVBoxLayout, QWidget

from ledger import screens, tabs
from ledger.layout import BAR_HEIGHT, Layout, Rect, bar_rect
from ledger.overlay import draw_tick
from ledger.settings import Settings
from ledger.theme import GREEN, MUTED, PANEL, RAISED, RED, SURFACE, TEXT
from ledger.win import GameWindow

BUTTONS = {
    "record_tab": ("Record tab", "Record tab: record every item of the open tab"),
    "record_all": ("Record all", "Record all: record every tab, one after the other"),
    "check": ("Check", "Check: label sales, or look for sold and new items in the open tab"),
    "prices": ("Prices", "Prices: show all recorded prices"),
    "overlay": ("Hide", "Overlay: hide or show everything"),
}
IDLE_MS = 20_000
WIDE = 620  # below this width, at 100%, only icons are shown


class Bar(QWidget):
    clicked = Signal(str)
    changed = Signal()  # size or place, to be saved
    settings_wanted = Signal()

    def __init__(self, settings: Settings):
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool
        super().__init__(None, flags | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setMouseTracking(True)
        self.settings = settings
        self._problems: dict[str, str] = {}
        self._counters: dict[str, str] = {}
        self._mode: str | None = None
        self._last_mode: str | None = None
        self._done = self._total = 0
        self._game: GameWindow | None = None
        self._layout: Layout | None = None
        self._factor = 1.0
        self._drag: tuple[str, QPointF, Rect] | None = None
        self.buttons = {action: self._button(action) for action in BUTTONS}
        self._message = QLabel()
        self._message.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self._message.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._text = ""
        self._row = QHBoxLayout()
        for button in self.buttons.values():
            self._row.addWidget(button)
        self._row.addStretch(1)
        column = QVBoxLayout(self)
        column.addLayout(self._row)
        column.addWidget(self._message)
        self.idle_timer = QTimer(self, interval=IDLE_MS)
        self.idle_timer.timeout.connect(self._idle)

    def place(self, game: GameWindow, layout: Layout) -> None:
        """Where the user put it, otherwise in the free strip below the merchant grid."""
        self._game, self._layout = game, layout
        scale = layout.pitch / tabs.PITCH
        position, width = self.settings.bar_position, self.settings.bar_width
        height = round(BAR_HEIGHT * self.settings.bar_scale / 100 * scale)
        if position and screens.is_visible(*position):
            rect = Rect(*position, width or round(805 * scale), height)
        else:
            free = bar_rect(layout, self.settings.bar_scale)
            rect = Rect(game.x + free.x, game.y + free.y, min(width or free.w, free.w), free.h)
        screens.set_rect(self, rect)
        self._factor = rect.h / BAR_HEIGHT / self.devicePixelRatioF()
        self._refresh()

    def wake(self) -> None:
        if self._game:
            self.show()
            self.raise_()
            self.idle_timer.start()

    def set_progress(self, text: str, done: int, total: int, tabs_left: int, mode: str | None) -> None:
        finished = mode is None and total > 0 and done == total
        self._last_mode = (self._mode or self._last_mode) if finished else mode
        self._mode, self._done, self._total = mode, done, total
        self._counters = {
            "record_tab": str(total - done) if mode and total > done else "",
            "record_all": str(tabs_left) if mode == "all" and tabs_left else "",
        }
        running = {"current": "record_tab", "all": "record_all"}
        for action, button in self.buttons.items():
            state = "running" if running.get(mode) == action else ""
            if finished and running.get(self._last_mode) == action:
                state = "done"
            button.setProperty("state", state)
        self._text = text
        self._refresh()

    def set_key_problem(self, action: str, problem: str) -> None:
        self._problems[action] = problem
        self._refresh()

    def set_scale(self, percent: int) -> None:
        self.settings.bar_scale = max(70, min(200, percent))
        self._replace()

    def set_width(self, width: int) -> None:
        self.settings.bar_width = max(round(220 * self._factor), width)
        self._replace()

    def counter(self, action: str) -> str:
        return self._counters.get(action, "")

    def rect_on_screen(self) -> Rect:
        return screens.get_rect(self)

    def message_fits(self) -> bool:
        return self._message.text() == self._text

    def _replace(self) -> None:
        if self._game:
            self.place(self._game, self._layout)

    def _idle(self) -> None:
        if self._mode is None and not self.underMouse():
            self.idle_timer.stop()
            self.hide()

    def _button(self, action: str) -> QToolButton:
        button = QToolButton()
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.setAccessibleName(BUTTONS[action][1])
        button.clicked.connect(lambda: self.clicked.emit(action))
        return button

    def _refresh(self) -> None:
        f = self._factor
        wide = self.width() >= WIDE * f
        text_size, icon = max(round(13 * f), 9), round(18 * f)
        self.layout().setContentsMargins(round(14 * f), round(5 * f), round(14 * f), round(7 * f))
        self.layout().setSpacing(round(3 * f))
        self._row.setSpacing(round(5 * f))
        for action, button in self.buttons.items():
            name, explanation = BUTTONS[action]
            key, count = self.settings.keys[action], self.counter(action)
            problem = self._problems.get(action, "")
            button.setProperty("problem", bool(problem))
            button.setIcon(draw_icon(action, icon * 2, _icon_colour(button)))
            button.setIconSize(QSize(icon, icon))
            button.setText(f"{name} {key}" + (f" ({count})" if count else "") if wide else count)
            by_text = Qt.ToolButtonStyle.ToolButtonTextBesideIcon if button.text() else None
            button.setToolButtonStyle(by_text or Qt.ToolButtonStyle.ToolButtonIconOnly)
            button.setToolTip(problem or f"{explanation} ({key})")
            button.setFixedHeight(round(30 * f))
        self.setStyleSheet(
            f"""QToolButton {{ background: {SURFACE}; color: {TEXT}; border: 1px solid transparent;
                border-radius: {round(15 * f)}px; padding: 0 {round(7 * f)}px; font-size: {text_size}px; }}
            QToolButton:hover {{ background: {RAISED}; }}
            QToolButton[state="running"] {{ border-color: {RED}; background: #4A1D22; }}
            QToolButton[state="done"] {{ border-color: {GREEN}; background: #1D3A26; }}
            QToolButton[problem="true"] {{ color: #FF8787; border-color: {RED}; }}
            QLabel {{ color: {TEXT}; font-size: {text_size}px; }}"""
        )
        font = self._message.font()
        font.setPixelSize(text_size)
        room = self.width() - 2 * round(14 * f)
        self._message.setFont(font)
        self._message.setText(QFontMetrics(font).elidedText(self._text, Qt.TextElideMode.ElideRight, room))
        self._message.setToolTip(self._text)
        self.update()

    # Drawing, moving and resizing

    def paintEvent(self, _event) -> None:  # noqa: N802 (Qt name)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        f, area = self._factor, QRectF(self.rect())
        panel = QColor(PANEL)
        panel.setAlphaF(0.92)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(panel)
        painter.drawRoundedRect(area, 12 * f, 12 * f)
        painter.setBrush(QColor(MUTED))
        for n in range(3):
            painter.drawEllipse(QPointF(7 * f, (20 + (n - 1) * 6) * f), 1.5 * f, 1.5 * f)
        painter.setPen(QPen(QColor(MUTED), max(1.0, f)))
        for size in (4, 8):
            painter.drawLine(
                QPointF(area.right() - size * f, area.bottom() - 3 * f),
                QPointF(area.right() - 3 * f, area.bottom() - size * f),
            )
        if self._total:
            width = area.width() - 24 * f
            line = QRectF(12 * f, area.bottom() - 3 * f, width, 2 * f)
            painter.fillRect(line, QColor(RAISED))
            line.setWidth(width * self._done / self._total)
            painter.fillRect(line, QColor(GREEN if self._done == self._total else RED))

    def _zone(self, at: QPointF) -> str:
        if at.x() >= self.width() - 14 * self._factor and at.y() >= self.height() / 2:
            return "resize"
        return "move"

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag = self._zone(event.position()), event.globalPosition(), self.rect_on_screen()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag is None:
            corner = self._zone(event.position()) == "resize"
            self.setCursor(Qt.CursorShape.SizeFDiagCursor if corner else Qt.CursorShape.SizeAllCursor)
            return
        zone, start, rect = self._drag
        moved = (event.globalPosition() - start) * self.devicePixelRatioF()
        if zone == "move":
            self.settings.bar_position = round(rect.x + moved.x()), round(rect.y + moved.y())
            self._replace()
        else:
            self.settings.bar_width = max(200, round(rect.w + moved.x()))
            scale = self._layout.pitch / tabs.PITCH
            self.set_scale(round((rect.h + moved.y()) / (BAR_HEIGHT * scale) * 100))

    def mouseReleaseEvent(self, _event) -> None:  # noqa: N802
        if self._drag:
            self._drag = None
            self.changed.emit()

    def mouseDoubleClickEvent(self, _event) -> None:  # noqa: N802
        self.settings_wanted.emit()


def _icon_colour(button: QToolButton) -> str:
    state = button.property("state")
    return {"running": "#FF8787", "done": GREEN}.get(state, "#FF8787" if button.property("problem") else TEXT)


def draw_icon(action: str, size: int, colour: str) -> QIcon:
    picture = QPixmap(size, size)
    picture.fill(Qt.GlobalColor.transparent)
    painter = QPainter(picture)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size / 24, size / 24)
    painter.setPen(QPen(QColor(colour), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    if action in ("record_tab", "record_all"):
        if action == "record_all":
            painter.drawArc(QRectF(8, 3, 13, 13), -60 * 16, 210 * 16)
            painter.translate(-2.5, 2.5)
        painter.drawEllipse(QRectF(5, 5, 14, 14))
        painter.setBrush(QColor(colour))
        painter.drawEllipse(QRectF(9.5, 9.5, 5, 5))
    elif action == "check":
        painter.drawRoundedRect(QRectF(4, 4, 16, 16), 4, 4)
        draw_tick(painter, QRectF(4, 4, 16, 16))
    elif action == "prices":
        for y in (6, 12, 18):
            painter.drawPoint(QPointF(4, y))
            painter.drawLine(QPointF(9, y), QPointF(20, y))
    else:
        painter.drawEllipse(QRectF(2.5, 6, 19, 12))
        painter.drawEllipse(QRectF(9, 9, 6, 6))
    painter.end()
    return QIcon(picture)
