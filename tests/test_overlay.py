from dataclasses import replace

import pytest
from helpers import cell
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter

from ledger.bar import BUTTONS, Bar
from ledger.flow import TabBar, View
from ledger.history import Row
from ledger.layout import BAR_AREA, Rect, expected_layout
from ledger.overlay import COLOURS, Label, Overlay, item_rect, label_position, slot_font
from ledger.recording import SoldSlot
from ledger.settings import Look, Settings
from ledger.win import GameWindow

GAME = GameWindow(0, 0, 2560, 1440)
LAYOUT = expected_layout(2560, 1440)
ONE = cell(0)


def row(name_right):
    return Row("X", False, None, 103, 143, name_right)


@pytest.fixture
def overlay(app):
    widget = Overlay(Settings(grid_lines=False))
    yield widget
    widget.close()


@pytest.fixture
def bar(app):
    widget = Bar(Settings())
    widget.place(GAME, LAYOUT)
    yield widget
    widget.close()


def picture(overlay, scaling=1.0):
    image = QImage(2560, 1440, QImage.Format.Format_ARGB32_Premultiplied)
    image.setDevicePixelRatio(scaling)
    image.fill(0)
    painter = QPainter(image)
    overlay.draw(painter, scaling)
    painter.end()
    image.setDevicePixelRatio(1.0)
    return image


def colour(image, x, y):
    return image.pixelColor(x, y)


def test_label_on_name_line():
    assert label_position(row(1321), 80) == (1433, 103)


def test_long_name_uses_price_line():
    assert label_position(row(1471), 80) == (1433, 143)


def test_item_rect():
    assert item_rect(cell(0, 8, w=2, h=2)) == (23, 776, 140, 140)


def test_mouse_passes_through(overlay):
    flags = overlay.windowFlags()
    for flag in ("WindowTransparentForInput", "WindowStaysOnTopHint", "WindowDoesNotAcceptFocus"):
        assert flags & getattr(Qt.WindowType, flag)


def test_colours():
    assert COLOURS["GUILD"] == "#7B2FBE" and COLOURS["SOLO"] == "#237A33"
    assert COLOURS["HOVER"] == COLOURS["UNKNOWN"] == "#8F5A0A"


def contrast(front: str, back: str) -> float:
    """Contrast ratio after WCAG 2. Readable text needs 4.5."""

    def light(colour: str) -> float:
        parts = [int(colour[n : n + 2], 16) / 255 for n in (1, 3, 5)]
        parts = [p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4 for p in parts]
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]

    high, low = sorted((light(front), light(back)), reverse=True)
    return (high + 0.05) / (low + 0.05)


@pytest.mark.parametrize("front,back", [
    *(("#FFFFFF", c) for c in COLOURS.values()),
    ("#E8EAED", "#16181D"), ("#E8EAED", "#23262E"), ("#F2C037", "#16181D")])  # fmt: skip
def test_label_contrast(front, back):
    assert contrast(front, back) >= 4.5


@pytest.mark.parametrize("style,border,fill", [("border", True, False), ("fill", False, True), ("both", True, True)])
def test_look(overlay, style, border, fill):
    overlay.settings.red = Look(style, "#E03131", 50, 3, False)
    overlay.show_view(GAME, LAYOUT, View("", red=(ONE,)))
    image = picture(overlay)
    assert (colour(image, 24, 250).alpha() > 200) == border
    assert (100 < colour(image, 58, 250).alpha() < 160) == fill


@pytest.mark.parametrize("scaling", [1.0, 1.25, 1.5])
def test_pixels_line_up(overlay, scaling):
    overlay.settings.red = Look("border", "#E03131", 35, 3, False)
    overlay.show_view(GAME, LAYOUT, View("", red=(cell(2, 1),)))
    image = picture(overlay, scaling)
    line = [x for x in range(150, 250) if colour(image, x, 320).alpha() > 128]
    assert abs(line[0] - 163) <= 1 and abs(line[-1] - 232) <= 1
    assert colour(image, 200, 320).alpha() == 0


def test_green_has_a_tick_only_if_set(overlay):
    def drawn(tick):
        overlay.settings.green = Look("fill", "#40C057", 0, 3, tick)
        overlay.show_view(GAME, LAYOUT, View("", green=(ONE,)))
        image = picture(overlay)
        return any(colour(image, x, y).alpha() > 100 for x in range(23, 93) for y in range(216, 286))

    assert drawn(True) and not drawn(False)


def test_tab_bars(overlay):
    bars = (TabBar(100, 200, "todo"), TabBar(216, 316, "current"), TabBar(332, 432, "done"))
    overlay.show_view(GAME, LAYOUT, View("", bars=bars))
    image = picture(overlay)
    assert [colour(image, x, 176).name().upper() for x in (150, 266, 382)] == ["#E03131", "#F2C037", "#40C057"]
    assert all(colour(image, x, 190).alpha() == 0 for x in (150, 266, 382))  # the names stay readable
    overlay.hide_bars()
    assert colour(picture(overlay), 150, 176).alpha() == 0


@pytest.mark.parametrize("text", ["1234.5 exalted", "10 chaos", "no price"])
def test_sold_price_fits_slot(app, text):
    font, lines = slot_font(text, 70)
    from PySide6.QtGui import QFontMetrics

    metrics = QFontMetrics(font)
    assert font.pixelSize() >= 13 and len(lines) * metrics.height() <= 70
    assert all(metrics.horizontalAdvance(line) <= 66 for line in lines)


def test_sold_slot_is_outlined(overlay):
    overlay.show_view(GAME, LAYOUT, View("", sold=(SoldSlot(ONE, "10 chaos"),)))
    assert colour(picture(overlay), 24, 280).name().upper() == "#F2C037"


def test_labels_are_drawn_beside_the_name(overlay):
    overlay.show_labels(GAME, LAYOUT, [Label(row(1321), "Guild 3", "GUILD", True)])
    image = picture(overlay)
    used = [x for x in range(1300, 1560) if colour(image, x, 112).alpha() > 200]
    assert used and min(used) >= 1333 and max(used) <= 1513
    assert colour(image, max(used) - 2, 112).name().upper() == "#7B2FBE"


def test_clear(overlay):
    overlay.show_view(GAME, LAYOUT, View("", red=(ONE,)))
    overlay.show_labels(GAME, LAYOUT, [Label(row(1321), "Guild 3", "GUILD", True)])
    overlay.clear()
    image = picture(overlay)
    assert not overlay.isVisible() and colour(image, 24, 250).alpha() == 0


# The bar


def test_bar_does_not_take_focus(bar):
    assert bar.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus
    assert not bar.windowFlags() & Qt.WindowType.WindowTransparentForInput


def test_bar_opens_in_its_free_strip(bar):
    rect = bar.rect_on_screen()
    assert rect.x >= BAR_AREA.x and rect.x + rect.w <= BAR_AREA.x + BAR_AREA.w
    assert rect.y >= BAR_AREA.y and rect.y + rect.h <= BAR_AREA.y + BAR_AREA.h


def test_buttons_send_their_action(bar):
    clicked = []
    bar.clicked.connect(clicked.append)
    for action in BUTTONS:
        bar.buttons[action].click()
    assert clicked == list(BUTTONS) == ["record_tab", "record_all", "check", "prices", "overlay"]


def test_active_button_is_highlighted(bar):
    bar.set_progress("Guild 3: 1 of 2", 1, 2, 0, "current")
    assert bar.buttons["record_tab"].property("state") == "running"
    bar.set_progress("Guild 3 complete: 2 items", 2, 2, 0, None)
    assert bar.buttons["record_tab"].property("state") == "done"
    bar.set_progress("All new sales read", 0, 0, 0, None)
    assert not bar.buttons["record_tab"].property("state")


def test_bar_counters(bar):
    bar.set_progress("Guild 3: 27 of 28", 27, 28, 4, "all")
    assert bar.counter("record_all") == "4" and bar.counter("record_tab") == "1"
    bar.set_progress("", 0, 0, 0, None)
    assert bar.counter("record_all") == "" and bar.counter("record_tab") == ""


@pytest.mark.parametrize("wanted,kept", [(20, 70), (130, 130), (500, 200)])
def test_bar_scales(bar, wanted, kept):
    bar.set_scale(wanted)
    assert bar.settings.bar_scale == kept


def test_narrow_bar_shows_icons_only(bar):
    assert "Check" in bar.buttons["check"].text() and "F7" in bar.buttons["check"].text()
    bar.settings.bar_width = 320
    bar.place(GAME, LAYOUT)
    assert bar.buttons["check"].text() == "" and "Check" in bar.buttons["check"].toolTip()
    assert "F7" in bar.buttons["check"].toolTip()


def test_bar_remembers_size_and_place(app):
    settings = Settings(bar_position=(300, 200), bar_scale=120, bar_width=400)
    bar = Bar(settings)
    bar.place(GAME, LAYOUT)
    assert bar.rect_on_screen() == Rect(300, 200, 400, round(64 * 1.2))


def test_bar_outside_all_screens_falls_back(app):
    bar = Bar(Settings(bar_position=(90000, 90000)))
    bar.place(GAME, LAYOUT)
    assert bar.rect_on_screen().y >= BAR_AREA.y


def test_bar_hides_when_idle(bar):
    bar.wake()
    assert bar.isVisible() and bar.idle_timer.isActive() and bar.idle_timer.interval() == 20_000
    bar.idle_timer.timeout.emit()
    assert not bar.isVisible()


@pytest.mark.parametrize("busy", ["recording", "mouse"])
def test_bar_stays_while_in_use(bar, busy, monkeypatch):
    bar.wake()
    if busy == "recording":
        bar.set_progress("Guild 3: 1 of 2", 1, 2, 0, "current")
    else:
        monkeypatch.setattr(bar, "underMouse", lambda: True)
    bar.idle_timer.timeout.emit()
    assert bar.isVisible()


def test_key_problem_is_shown(bar):
    bar.set_key_problem("check", "F7 is used by another program")
    assert bar.buttons["check"].property("problem") and "another program" in bar.buttons["check"].toolTip()
    bar.set_key_problem("check", "")
    assert not bar.buttons["check"].property("problem")


@pytest.mark.parametrize("text", [
    "Guild 12: 14 items gone, assumed sold, 3 items without details also gone (120/144)",
    "Guild 12: same text as another item. If there are two, press Ctrl+C again (120/144)",
    "Guild 12: another item. Record this tab again (120/144)",
    "Guild 12: the copied text is from another item. Press Ctrl+C again (120/144)",
    "Guild 12 complete: 144 items. Open a red tab, press Ctrl+Shift+F10",
    "Price not readable: Overpowering Storm Dagger of the Cha. Scroll a little, press again",
    "Could not tell these rows apart. Scroll a little, press again",
    "Rename this tab to Solo # or Guild #, or scroll it fully into view",
    "Starting point set. Sales from now on count as new"])  # fmt: skip
def test_long_messages_fit(bar, text):
    bar.set_progress(text, 120, 144, 11, "all")
    assert bar.message_fits()


def test_settings_look_is_used_at_once(overlay):
    overlay.show_view(GAME, LAYOUT, View("", red=(ONE,)))
    overlay.settings.red = replace(overlay.settings.red, style="fill", colour="#0000FF", opacity=100)
    assert colour(picture(overlay), 58, 250) == QColor("#0000FF")
