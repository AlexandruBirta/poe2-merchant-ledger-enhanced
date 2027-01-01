"""The bar under the user's mouse, and how it is drawn."""

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from ledger.bar import Bar
from ledger.layout import expected_layout
from ledger.settings import Settings
from ledger.theme import GREEN, RED
from ledger.win import GameWindow

LEFT, NONE = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton


@pytest.fixture
def bar(app):
    widget = Bar(Settings())
    widget.place(GameWindow(0, 0, 2560, 1440), expected_layout(2560, 1440))
    widget.show()
    widget.saved = []
    widget.changed.connect(lambda: widget.saved.append(widget.rect_on_screen()))
    yield widget
    widget.close()


def mouse(widget, kind, at, by=(0, 0), button=LEFT):
    spot, there = QPointF(*at), QPointF(widget.x() + at[0] + by[0], widget.y() + at[1] + by[1])
    held = button if kind != QEvent.Type.MouseButtonRelease else NONE
    QApplication.sendEvent(widget, QMouseEvent(kind, spot, there, button, held, Qt.NoModifier))


def drag(widget, at, by, button=LEFT):
    spot = QPointF(widget.x() + at[0], widget.y() + at[1])
    for kind, moved in (("MouseButtonPress", (0, 0)), ("MouseMove", by), ("MouseButtonRelease", by)):
        there = spot + QPointF(*moved)
        held = NONE if kind == "MouseButtonRelease" else button
        kind = getattr(QEvent.Type, kind)
        QApplication.sendEvent(widget, QMouseEvent(kind, QPointF(*at), there, button, held, Qt.NoModifier))


def test_dragging_moves_the_bar_and_saves_once(bar):
    before = bar.rect_on_screen()
    drag(bar, (5, 20), (40, -300))
    after = bar.rect_on_screen()
    assert (after.x, after.y) == (before.x + 40, before.y - 300)
    assert (after.w, after.h) == (before.w, before.h)
    assert bar.settings.bar_position == (after.x, after.y) and bar.saved == [after]


def test_dragging_the_corner_resizes_the_bar(bar):
    drag(bar, (5, 20), (0, -300))
    before = bar.rect_on_screen()
    drag(bar, (before.w - 3, before.h - 3), (-100, 32))
    after = bar.rect_on_screen()
    assert (after.x, after.y) == (before.x, before.y)
    assert after.w == before.w - 100 and after.h == before.h + 32
    assert bar.settings.bar_scale == 150


@pytest.mark.parametrize("by,width,scale", [((-3000, -3000), 200, 70), ((0, 3000), 805, 200)])
def test_bar_stays_usable_however_far_it_is_dragged(bar, by, width, scale):
    drag(bar, (bar.width() - 3, bar.height() - 3), by)
    assert (bar.settings.bar_width, bar.settings.bar_scale) == (width, scale)


def test_right_button_moves_nothing(bar):
    before = bar.rect_on_screen()
    drag(bar, (5, 20), (40, -300), Qt.MouseButton.RightButton)
    assert bar.rect_on_screen() == before and bar.saved == []


def test_cursor_shows_what_a_drag_does(bar):
    mouse(bar, QEvent.Type.MouseMove, (5, 20), button=NONE)
    assert bar.cursor().shape() == Qt.CursorShape.SizeAllCursor
    mouse(bar, QEvent.Type.MouseMove, (bar.width() - 3, bar.height() - 3), button=NONE)
    assert bar.cursor().shape() == Qt.CursorShape.SizeFDiagCursor


def test_double_click_opens_the_window(bar):
    opened = []
    bar.settings_wanted.connect(lambda: opened.append(1))
    QTest.mouseDClick(bar, LEFT, pos=bar.rect().topLeft() + QPointF(5, 20).toPoint())
    assert opened == [1]


def test_progress_line_shows_the_part_that_is_done(bar):
    bar.set_progress("", 5, 10, 0, "current")
    picture, y = bar.grab().toImage(), bar.height() - 2
    assert picture.pixelColor(bar.width() // 4, y).name().upper() == RED
    assert picture.pixelColor(bar.width() * 3 // 4, y).name().upper() != RED
    bar.set_progress("", 10, 10, 0, None)
    assert bar.grab().toImage().pixelColor(bar.width() * 3 // 4, y).name().upper() == GREEN


def test_a_shortened_message_can_be_read_in_full(bar):
    bar.set_progress("Scroll down " * 40, 0, 0, 0, None)
    assert not bar.message_fits() and bar.toolTip() == bar.text
    bar.set_progress("Done", 0, 0, 0, None)
    assert bar.message_fits() and bar.toolTip() == ""


def test_text_is_large_and_every_button_fits(bar):
    bar.set_progress("Solo 7: 17 of 50", 17, 50, 9, "all")
    QApplication.processEvents()
    assert bar.buttons["record_all"].fontInfo().pixelSize() >= 15
    assert all(b.text() and b.width() >= b.sizeHint().width() for b in bar.buttons.values())
    assert bar.buttons["overlay"].geometry().right() <= bar.width() - 14
