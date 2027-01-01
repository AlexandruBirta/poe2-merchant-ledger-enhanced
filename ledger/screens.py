"""Real screen pixels to Qt's units and back. Qt keeps a monitor's corner and scales everything inside it."""

from PySide6.QtCore import QRect
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QWidget

from ledger.layout import Rect


def screens() -> list[tuple[Rect, float]]:
    """Every monitor in real pixels, with its Windows display scaling."""
    return [(_real(s), s.devicePixelRatio()) for s in QGuiApplication.screens()]


def primary() -> Rect:
    return _real(QGuiApplication.primaryScreen())


def is_visible(x: int, y: int) -> bool:
    return any(r.x <= x < r.x + r.w and r.y <= y < r.y + r.h for r, _ in screens())


def scaling_at(x: int, y: int) -> float:
    return _monitor(x, y)[1]


def set_rect(widget: QWidget, rect: Rect) -> None:
    screen, scaling = _monitor(rect.x, rect.y)
    widget.setGeometry(
        QRect(
            round(screen.x + (rect.x - screen.x) / scaling),
            round(screen.y + (rect.y - screen.y) / scaling),
            round(rect.w / scaling),
            round(rect.h / scaling),
        )
    )


def get_rect(widget: QWidget) -> Rect:
    place = widget.geometry()
    screen = widget.screen().geometry()
    scaling = widget.devicePixelRatioF()
    return Rect(
        round(screen.x() + (place.x() - screen.x()) * scaling),
        round(screen.y() + (place.y() - screen.y()) * scaling),
        round(place.width() * scaling),
        round(place.height() * scaling),
    )


def _real(screen) -> Rect:
    place, scaling = screen.geometry(), screen.devicePixelRatio()
    return Rect(place.x(), place.y(), round(place.width() * scaling), round(place.height() * scaling))


def _monitor(x: int, y: int) -> tuple[Rect, float]:
    found = [(r, s) for r, s in screens() if r.x <= x < r.x + r.w and r.y <= y < r.y + r.h]
    return found[0] if found else (primary(), QGuiApplication.primaryScreen().devicePixelRatio())
