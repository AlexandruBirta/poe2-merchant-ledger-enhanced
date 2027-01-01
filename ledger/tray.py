"""The icon beside the Windows clock."""

from collections.abc import Callable

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from ledger import APP_NAME
from ledger.theme import GREEN, PANEL, YELLOW


class Tray(QSystemTrayIcon):
    def __init__(self, entries: dict[str, Callable[[], None]]):
        super().__init__(app_icon())
        self.setToolTip(APP_NAME)
        self._menu = QMenu()
        for text, action in entries.items():
            self._menu.addAction(text).triggered.connect(lambda _=False, action=action: action())
        self.setContextMenu(self._menu)
        first = next(iter(entries.values()))
        self.activated.connect(lambda how: first() if how == QSystemTrayIcon.ActivationReason.Trigger else None)


def app_icon() -> QIcon:
    """A ledger page with a green tick, drawn here so that no image file is needed."""
    picture = QPixmap(64, 64)
    picture.fill(Qt.GlobalColor.transparent)
    painter = QPainter(picture)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(PANEL))
    painter.drawRoundedRect(QRectF(2, 2, 60, 60), 14, 14)
    font = QFont("Segoe UI", weight=QFont.Weight.Bold)
    font.setPixelSize(38)
    painter.setFont(font)
    painter.setPen(QColor(YELLOW))
    painter.drawText(QRectF(0, 0, 56, 60), Qt.AlignmentFlag.AlignCenter, "L")
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(GREEN))
    painter.drawEllipse(QRectF(38, 38, 18, 18))
    painter.end()
    return QIcon(picture)
