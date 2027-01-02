import random
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal

import pytest
from helpers import at, full_screen, icon, item
from PIL import Image, ImageDraw
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget

from ledger import app as app_module
from ledger.app import Controller
from ledger.bar import Bar
from ledger.flow import Flow
from ledger.intake import Intake
from ledger.layout import Rect
from ledger.overlay import Overlay
from ledger.prices import price_list, sums
from ledger.recording import Recorder
from ledger.settings import Settings
from ledger.store import Round, Store, StoredItem, Tab
from ledger.win import GameWindow

GAME = GameWindow(0, 0, 2560, 1440)
MAIN, RIGHT = Rect(0, 0, 2560, 1440), Rect(2560, 0, 2560, 1440)
OUTSIDE, FIRST_SLOT = (1700, 1300), (50, 250)


class FakePrices(QWidget):
    moved = Signal(object)

    def __init__(self):
        super().__init__()
        self.is_open, self.rect_now, self.away = False, None, False

    def open_at(self, rect):
        self.is_open, self.rect_now = True, rect
        self.show()

    def close_list(self):
        self.is_open = False
        self.hide()

    def rect_on_screen(self):
        return self.rect_now

    def set_away(self, away):
        self.away = away

    def refresh(self):
        pass


class World:
    """A game screen without a game."""

    def __init__(self, path):
        self.store = Store(path)
        self.settings = Settings()
        self.overlay, self.bar, self.prices = Overlay(self.settings), Bar(self.settings), FakePrices()
        self.screen, self.captures, self.own = None, 0, None
        self.mouse, self.game, self.now = OUTSIDE, GAME, at(0)
        self.monitors, self.active = [(MAIN, 1.0), (RIGHT, 1.0)], None
        flow = Flow(Recorder(self.store), self.store, lambda action: self.settings.keys[action])
        self.c = Controller(
            self.store, flow, Intake(self.store), self.settings, self.overlay, self.bar, self.prices,
            capture=self.capture, mouse=lambda _: self.mouse, find_game=lambda: self.game,
            screens=lambda: (self.monitors, MAIN), clock=lambda: self.now)  # fmt: skip
        self.c.front_changed.connect(lambda on: setattr(self, "active", on))
        self.c.game_tick()

    def capture(self, _window, own):
        self.captures += 1
        self.own = own
        return self.screen

    def later(self, seconds):
        self.now += timedelta(seconds=seconds)

    def key(self, action, screen=None):
        if screen is not None:
            self.screen = screen
        self.later(1)
        self.c.key(action)

    def copy(self, text, place=None):
        """Move to a slot, wait, press Ctrl+C."""
        if place:
            self.mouse = (23 + 70 * place[0] + 30, 216 + 70 * place[1] + 30)
        self.c.mouse_tick()
        self.later(0.5)
        self.c.mouse_tick()
        reads = []
        self.c.clipboard_changed(lambda: reads.append(1) or text)
        return len(reads)

    @property
    def message(self):
        return self.bar.text

    @property
    def view(self):
        return self.overlay.view


@pytest.fixture
def w(app, tmp_path):
    world = World(tmp_path / "data.json")
    yield world
    for widget in (world.overlay, world.bar, world.prices):
        widget.close()


@pytest.fixture
def merchant(img_solo7):
    """Only the merchant is open."""
    screen = full_screen(img_solo7)
    ImageDraw.Draw(screen).rectangle((880, 0, 2560, 1440), fill="black")
    return screen


@pytest.fixture
def history(img_a):
    """Only Sales History is open."""
    screen = full_screen(img_a)
    ImageDraw.Draw(screen).rectangle((0, 0, 880, 1440), fill="black")
    return screen


@pytest.fixture
def both(img_f):
    return full_screen(img_f)


def few_items(screen, keep):
    """The merchant tab with only the first items of the top row, and how it looks with a slot emptied."""
    empty = screen.crop((23 + 5 * 70, 216 + 7 * 70, 23 + 6 * 70, 216 + 8 * 70))
    result = screen.copy()
    for row in range(5):
        for col in range(12):
            if row or col >= keep:
                result.paste(empty, (23 + col * 70, 216 + row * 70))
    return result


def without(screen, col):
    result = screen.copy()
    result.paste(screen.crop((23 + 5 * 70, 216 + 7 * 70, 23 + 6 * 70, 216 + 8 * 70)), (23 + col * 70, 216))
    return result


def stored(w, tab="Guild 3", name="Glyph Scar Sapphire", price="10 chaos", state="present", minute=-60, stat="5% Life"):
    known = next((t for t in w.store.data.tabs if t.name == tab), None)
    if known is None:
        known = Tab(w.store.next_id(), tab, tab.split()[0].upper(), at(minute), True, False)
        w.store.data.tabs.append(known)
    entry = StoredItem(
        w.store.next_id(), known.id, tab, known.group, 0, 0, 1, 1, icon(10), item(name, price, stat), at(minute),
        at(minute), None, state)  # fmt: skip
    w.store.data.items.append(entry)
    return entry


def skip_baseline(w, history):
    """A starting point whose sales are older than everything on the screen."""
    w.key("check", history)
    w.store.data.sales = w.store.data.sales[-3:]


# The whole way


def test_full_cycle_without_and_then_with_history(w, merchant, history):
    skip_baseline(w, history)
    tab = few_items(merchant, 3)
    w.key("record_tab", tab)
    assert len(w.view.red) == 3
    names = ["Glyph Scar Sapphire", "Doom Loop Ruby", "Dire Song Emerald"]
    for col, name in enumerate(names):
        w.copy(item(name, "10 chaos", f"{col + 5}% increased Life").raw, (col, 0))
    assert w.message == "Solo 7 complete: 3 items" and w.store.data.round is None
    w.mouse = OUTSIDE
    w.key("check", without(tab, 0))
    assert [(x.name, x.tab, x.status) for x in price_list(w.store.data) if x.status != "in tab"] == [
        ("Glyph Scar Sapphire", "Solo 7", "sold?")]  # fmt: skip
    assert w.view.sold[0].text == "10 chaos"
    w.key("check", history)
    line = next(x for x in price_list(w.store.data) if x.name == "Glyph Scar Sapphire")
    assert line.status == "sold"
    assert sums(price_list(w.store.data))["SOLO", "sold"] == {"Chaos Orb": Decimal(10)}


# The price list


def test_prices_never_read_the_screen(w):
    w.key("prices"), w.c.click("prices"), w.c.click("prices")
    assert w.captures == 0 and w.prices.is_open


def test_prices_open_at_default_then_toggle(w):
    w.key("prices")
    assert w.prices.is_open and w.prices.rect_now == Rect(890, 130, 680, 1020)
    w.key("prices")
    assert not w.prices.is_open


def test_prices_without_the_game(w):
    w.game = None
    w.c.click("prices")
    assert w.prices.rect_now == Rect(940, 210, 680, 1020)


def test_dragged_prices_return_to_that_place(w):
    w.key("prices")
    w.prices.moved.emit(Rect(2700, 50, 700, 900))
    w.key("prices"), w.key("prices")
    assert w.prices.rect_now == Rect(2700, 50, 700, 900) == w.settings.prices_place


@pytest.mark.parametrize("while_open", [True, False])
def test_prices_reset_after_monitor_change(w, while_open):
    w.key("prices")
    w.prices.moved.emit(Rect(2700, 50, 700, 900))
    w.prices.rect_now = Rect(2700, 50, 700, 900)
    if not while_open:
        w.key("prices")
    w.game = None
    w.c.game_tick()
    w.monitors = [(MAIN, 1.0)]
    w.game = GAME
    w.c.game_tick()
    if not while_open:
        w.key("prices")
    assert w.prices.is_open and w.prices.rect_now == Rect(890, 130, 680, 1020)


@pytest.mark.parametrize("place,stays", [(Rect(890, 130, 680, 1020), False), (Rect(2700, 50, 700, 900), True)])
def test_prices_close_when_covering_a_read_panel(w, history, place, stays):
    w.settings.prices_place = place
    w.key("prices")
    w.key("check", history)
    assert w.prices.is_open == stays


@pytest.mark.parametrize("place,away", [(Rect(890, 130, 680, 1020), True), (Rect(2700, 50, 700, 900), False)])
def test_prices_hide_with_game_only_on_its_monitor(w, place, away):
    w.settings.prices_place = place
    w.key("prices")
    w.game = None
    w.c.game_tick()
    assert w.prices.away == away
    w.game = GAME
    w.c.game_tick()
    assert not w.prices.away


# Reading the screen


def test_capture_gets_all_own_windows(w, merchant):
    w.key("check", merchant)
    assert set(w.own) == {w.overlay, w.bar, w.prices}


def test_failed_calibration_records_nothing(w, merchant):
    ImageDraw.Draw(merchant).rectangle((300, 500, 700, 900), fill="black")
    w.key("record_tab", merchant)
    assert "Move the mouse off the grid" in w.message and w.store.data.tabs == []
    assert w.c.health.calibration_problem


def test_new_window_size_calibrates_again(w, merchant, monkeypatch):
    sizes = []
    original = app_module.calibrate
    monkeypatch.setattr(app_module, "calibrate", lambda image: sizes.append(image.size) or original(image))
    w.key("check", merchant), w.key("check", merchant)
    wider = Image.new("RGB", (3440, 1440))
    wider.paste(merchant)
    w.game = GameWindow(0, 0, 3440, 1440)
    w.key("check", wider)
    assert sizes == [(2560, 1440), (3440, 1440)]


@pytest.mark.parametrize("action", ["check", "record_tab", "record_all"])
def test_one_capture_per_press(w, both, action):
    w.key(action, both)
    assert w.captures == 1


def test_nothing_is_read_when_game_not_in_front(w, merchant):
    w.game = None
    w.key("check", merchant)
    assert w.captures == 0


def test_clipboard_read_once_and_only_while_recording(w, merchant):
    assert w.copy("secret", (0, 0)) == 0
    w.mouse = OUTSIDE
    w.key("record_tab", merchant)
    assert w.copy(item().raw, (0, 0)) == 1
    w.game = None
    assert w.copy(item().raw, (1, 0)) == 0


def test_other_text_is_ignored(w, merchant):
    w.key("record_tab", merchant)
    before = w.message
    w.copy("hello guild", (0, 0))
    assert w.message == before and len(w.view.green) == 0


def test_incomplete_item_text_is_explained(w, merchant):
    w.key("record_tab", merchant)
    w.copy("Item Class: Rings\nRarity: Rare\nDoom\nRing\n--------\nItem Level: 5", (0, 0))
    assert "modifier" in w.message


def test_locked_clipboard(w, merchant):
    w.key("record_tab", merchant)

    def locked():
        raise OSError

    point_at(w, 0)
    w.c.clipboard_changed(locked)
    assert w.message == "Press Ctrl+C again" and len(w.view.red) == 50


def test_repeated_clipboard_notice_counts_once(w, merchant):
    w.key("record_tab", merchant)
    text = item().raw
    w.copy(text, (0, 0)), w.copy(text, (1, 0))
    w.later(0.1)
    w.c.clipboard_changed(lambda: text)
    assert len(w.view.green) == 1  # one Ctrl+C reported twice confirms nothing
    w.later(1.5)  # time to read the question and to press again
    w.c.clipboard_changed(lambda: text)
    assert len(w.view.green) == 2


def test_mouse_tick_never_captures_or_reads_clipboard(w, merchant):
    w.key("record_tab", merchant)
    for x in range(0, 900, 50):
        w.mouse = (x, 400)
        w.c.mouse_tick()
    assert w.captures == 1


# Buttons and keys


@pytest.mark.parametrize("action,key", [("record_tab", "F8"), ("record_all", "F10"), ("check", "F7")])
def test_clicking_read_buttons_only_shows_the_key(w, action, key):
    w.c.click(action)
    assert w.captures == 0 and w.message.startswith(f"Press {key}")


@pytest.mark.parametrize("action", ["record_tab", "record_all"])
def test_clicking_active_record_button_stops(w, merchant, action):
    w.key(action, merchant)
    w.c.click(action)
    assert w.store.data.round is None and not w.overlay.isVisible() and "stopped" in w.message


def test_overlay_off_and_on(w, merchant):
    w.key("record_tab", merchant)
    w.key("overlay")
    assert not w.overlay.isVisible() and not w.bar.isVisible()
    assert w.copy(item().raw, (0, 0)) == 0
    w.key("overlay")
    assert w.bar.isVisible() and not w.overlay.isVisible()


def test_read_key_turns_the_overlay_on(w, merchant):
    w.key("overlay")
    w.key("check", merchant)
    assert w.bar.isVisible() and w.overlay.isVisible()


def test_keys_active_only_with_game_in_front(w):
    assert w.active is True
    w.game = None
    w.c.game_tick()
    assert w.active is False and not w.bar.isVisible()


def test_recording_returns_after_alt_tab(w, merchant):
    w.key("record_tab", merchant)
    w.game = None
    w.c.game_tick()
    assert not w.overlay.isVisible()
    w.game = GAME
    w.c.game_tick()
    assert w.overlay.isVisible() and len(w.view.red) == 50


# Which panel is open


def test_both_open_settles_sales_before_recording(w, both, history):
    skip_baseline(w, history)
    sold = stored(w, "Solo 7")
    w.key("check", both)
    assert sold.state == "sold" and len(w.view.red) == 50 and w.overlay.labels


def test_only_history_open(w, history):
    w.key("check", history)
    assert len(w.overlay.labels) == 11 and "Starting point" in w.message and "merchant" not in w.message


def test_only_merchant_open(w, merchant):
    w.key("record_tab", merchant)
    assert len(w.view.red) == 50 and w.message == "Solo 7: 0 of 50"


def test_recording_needs_the_merchant(w, history):
    w.key("record_tab", history)
    assert "Open a merchant tab" in w.message


def test_neither_open(w):
    w.key("check", Image.new("RGB", (2560, 1440)))
    assert w.message == "Open a merchant tab or Sales History"


def test_hover_popup_covering_grid_does_not_record(w, both):
    w.key("record_tab", both)
    before = len(w.store.data.items)
    w.copy(item().raw, (0, 0))
    w.mouse = OUTSIDE
    ImageDraw.Draw(both).rectangle((300, 300, 700, 900), fill="black")
    w.key("record_tab", both)
    assert len(w.store.data.items) == before and "Move the mouse off the grid" in w.message


@pytest.mark.parametrize("y", [172, 190, 212])
def test_mouse_in_tab_strip_pauses(w, merchant, y):
    w.key("record_all", merchant)
    w.mouse = (400, y)
    w.c.mouse_tick()
    assert w.view.red == () and w.view.bars
    w.copy(item().raw, (0, 0))
    assert w.store.data.items[0].item is None


@pytest.mark.parametrize("x", [30, 850])
def test_mouse_on_scroll_arrow_hides_bars(w, merchant, x):
    w.key("record_all", merchant)
    w.mouse = (x, 190)
    w.c.mouse_tick()
    assert w.view.bars == ()


def test_mouse_still_on_the_open_tab_keeps_the_recording(w, merchant):
    """Click a tab, press the key at once: the mouse is still on the name of that tab."""
    w.mouse = (320, 190)  # Solo 7, the open tab
    w.key("record_all", merchant)
    w.c.mouse_tick()
    assert len(w.view.red) == 50
    w.copy(item().raw, (0, 0))
    assert len(w.view.green) == 1


@pytest.mark.parametrize("y,pauses", [(190, True), (248, False), (300, True), (470, True), (520, False)])
def test_tab_list_beside_the_grid_pauses(w, img_armours, y, pauses):
    """It stays open while recording. Only its row of the open tab (Solo 3) cannot open another one."""
    w.key("record_all", full_screen(img_armours))
    assert len(w.view.red) == 10
    w.mouse = (980, y)
    w.c.mouse_tick()
    assert (w.view.red == ()) == pauses
    w.copy(item().raw.replace("Jewels", "Body Armours"), (0, 0))
    assert (w.store.data.items[0].item is None) == pauses


def test_without_tab_list_its_place_does_not_pause(w, merchant):
    w.key("record_all", merchant)
    w.mouse = (980, 300)
    w.c.mouse_tick()
    assert len(w.view.red) == 50


def test_mouse_over_an_empty_slot_hides_nothing(w, merchant):
    w.mouse = (23 + 5 * 70 + 30, 216 + 8 * 70 + 30)
    w.key("record_all", merchant)
    assert len(w.view.red) == 50


def test_steady_needs_same_item_for_100_ms(w, merchant):
    w.key("record_tab", merchant)
    w.mouse = FIRST_SLOT
    w.c.mouse_tick()
    w.later(0.05)
    w.c.mouse_tick()
    w.c.clipboard_changed(lambda: item().raw)
    assert "Hold the mouse still" in w.message
    w.later(0.5)
    w.c.mouse_tick()
    w.c.clipboard_changed(lambda: item().raw)
    assert len(w.view.green) == 1


def test_mouse_on_grid_skips_recording_only(w, both):
    w.mouse = FIRST_SLOT
    w.key("record_tab", both)
    assert w.overlay.labels and w.store.data.tabs == [] and "Move the mouse off the grid" in w.message


# Labels


def test_check_labels_rows(w, history):
    skip_baseline(w, history)
    stored(w)
    w.key("check", history)
    label = next(x for x in w.overlay.labels if "GLYPH" in x.row.name.upper())
    assert (label.text, label.group, label.confirmed) == ("Guild 3", "GUILD", False)


def test_message_says_whether_to_keep_scrolling(w, history):
    skip_baseline(w, history)
    w.key("check", history)
    assert w.message == "All new sales read"


def with_popup(window, popup):
    """The shield's popup as it appears when its row is hovered."""
    result = window.copy()
    result.paste(popup.crop((60, 45, 940, 615)), (600, 300))
    return result


SHIELD_STATS = (
    "{ Unique Modifier }\n135% increased Armour\nGain 1% of Damage as Fire Damage per 1% Chance to Block\n"
    "+37% to Fire Resistance\n+25% to Chaos Resistance\n+160 to Stun Threshold"
)


def test_hover_uses_row_under_mouse(w, history, img_c):
    name = "Chernobog's Pillar Blacksteel Tower Shield"
    stored(w, "Guild 3", name, "4 chaos", stat=SHIELD_STATS), stored(w, "Solo 5", name, "4 chaos", stat="9% Life")
    w.key("check", history)
    row = next(x.row for x in w.overlay.labels if "CHERNOBOG" in x.row.name.upper())
    w.mouse = (1200, row.y + 10)
    w.key("check", with_popup(history, img_c))
    label = next(x for x in w.overlay.labels if "CHERNOBOG" in x.row.name.upper())
    assert (label.text, label.confirmed) == ("Guild 3", True)
    assert len(w.overlay.labels) == 11


@pytest.mark.parametrize("rows,settled", [(0, True), (1, False), (4, False)])
def test_hover_after_scrolling_settles_nothing(w, history, img_c, rows, settled):
    """Another sale of the same name could be at this place now."""
    name = "Chernobog's Pillar Blacksteel Tower Shield"
    stored(w, "Guild 3", name, "4 chaos", stat=SHIELD_STATS), stored(w, "Solo 5", name, "4 chaos", stat="9% Life")
    w.key("check", history)
    row = next(x.row for x in w.overlay.labels if "CHERNOBOG" in x.row.name.upper())
    w.mouse = (1200, row.y + 10)
    screen = with_popup(history, img_c)
    handle = history.crop((1540, 88, 1556, 200))
    screen.paste(history.crop((1540, 210, 1556, 400)), (1540, 88))
    screen.paste(handle, (1540, 88 + 10 * rows))
    w.key("check", screen)
    sale = next(s for s in w.store.data.sales if "CHERNOBOG" in s.name.upper())
    assert sale.confirmed == settled
    assert settled or "scrolled" in w.message


def test_hover_works_when_the_popup_darkens_the_scrollbar(w, history, img_c):
    name = "Chernobog's Pillar Blacksteel Tower Shield"
    stored(w, "Guild 3", name, "4 chaos", stat=SHIELD_STATS), stored(w, "Solo 5", name, "4 chaos", stat="9% Life")
    w.key("check", history)
    w.mouse = (1200, next(x.row.y for x in w.overlay.labels if "CHERNOBOG" in x.row.name.upper()) + 10)
    screen = with_popup(history, img_c)
    screen.paste(history.crop((1540, 88, 1556, 400)).point(lambda v: v * 0.3), (1540, 88))
    w.key("check", screen)
    assert next(s for s in w.store.data.sales if "CHERNOBOG" in s.name.upper()).confirmed


def test_hover_without_list_reading(w, history, img_c):
    w.mouse = (1200, 960)
    w.key("check", with_popup(history, img_c))
    assert w.message == "Press F7 once with the mouse off the list"


def test_list_reading_expires_when_overlay_is_hidden(w, history, img_c):
    w.key("check", history)
    w.key("overlay"), w.key("overlay")
    w.mouse = (1200, 960)
    w.key("check", with_popup(history, img_c))
    assert w.message == "Press F7 once with the mouse off the list"


def test_unexpected_error_is_shown_and_logged(w, merchant, monkeypatch, caplog):
    def broken(_):
        raise RuntimeError("Glyph Scar Sapphire")

    monkeypatch.setattr(app_module, "read_history", broken)
    w.key("check", merchant)
    assert w.message == "Something failed. See Help in the app window"
    assert "RuntimeError" in caplog.text and "Glyph" not in caplog.text


def test_health(w, merchant):
    w.key("record_tab", merchant)
    w.copy(item().raw, (0, 0))
    health = w.c.health
    assert health.game_found and health.calibration_problem is None
    assert "F8" in health.last_key and "recorded" in health.last_copy
    assert "Glyph" not in health.last_key + health.last_copy


def test_log_says_why_nothing_was_recorded(w, merchant, history):
    w.mouse = FIRST_SLOT
    w.key("record_tab", merchant)
    assert w.c.health.last_key.endswith("sales list not read, tab not read: Move the mouse off the grid")
    w.mouse = OUTSIDE
    w.key("record_tab", history)
    assert w.c.health.last_key.endswith("sales list read, tab not read: Open a merchant tab first")


def test_darker_items_are_explained(w, merchant):
    w.key("record_tab", merchant)
    grid = (23, 216 + 70, 863, 216 + 4 * 70)  # three rows without an empty slot
    merchant.paste(merchant.crop(grid).point(lambda value: value * 8 // 10), grid)
    w.key("record_tab", merchant)
    assert "darker or brighter" in w.message


@pytest.mark.parametrize("x", [30, 830])
def test_tab_list_and_arrows_refuse_copies(w, merchant, x):
    w.key("record_all", merchant)
    w.mouse = (x, 190)
    w.c.mouse_tick()
    w.copy(item().raw, (0, 0))
    assert w.view.red == () and w.store.data.items[0].item is None


def test_slow_handling_does_not_turn_one_copy_into_two(w, merchant, monkeypatch):
    """The second notice of one Ctrl+C waits until the first one is handled."""
    w.key("record_tab", merchant)
    w.copy(item().raw, (0, 0))
    w.mouse = (23 + 70 + 30, 250)
    w.c.mouse_tick()
    w.later(1)
    monkeypatch.setattr(w.prices, "refresh", lambda: w.later(2))
    for _ in range(3):
        w.c.clipboard_changed(lambda: item().raw)
    assert len(w.view.green) == 1


def test_problem_is_in_health_until_a_key_works(w, merchant, monkeypatch):
    monkeypatch.setattr(w.store, "save", lambda: (_ for _ in ()).throw(PermissionError("Glyph")))
    w.key("record_tab", merchant)
    assert "PermissionError" in w.c.health.problem and "Glyph" not in w.c.health.problem
    monkeypatch.undo()
    w.key("record_tab", merchant)
    assert w.c.health.problem is None


def test_problem_after_a_click_is_shown(w, merchant, monkeypatch):
    w.key("record_tab", merchant)
    monkeypatch.setattr(w.store, "save", lambda: (_ for _ in ()).throw(OSError()))
    w.c.click("record_tab")
    assert w.message == "Something failed. See Help in the app window"


def test_one_ctrl_c_reads_the_clipboard_once(w, merchant):
    """GGG's rule: one reading for each key press, however often Windows reports it."""
    w.key("record_tab", merchant)
    reads = []
    w.mouse = FIRST_SLOT
    w.c.mouse_tick()
    w.later(0.5)
    for _ in range(4):
        w.c.clipboard_changed(lambda: reads.append(1) or item().raw)
        w.later(0.02)
    assert len(reads) == 1 and len(w.view.green) == 1


def point_at(w, col):
    w.mouse = (23 + 70 * col + 30, 250)
    w.c.mouse_tick()
    w.later(0.5)


@pytest.mark.parametrize("delay", [0.25, 0.5, 0.75, 1.0])
def test_held_ctrl_c_is_one_reading(w, merchant, delay):
    """Windows repeats a held key, first after 0.25 to 1 second, then up to 30 times a second."""
    w.key("record_tab", merchant)
    point_at(w, 0)
    reads = read_directly(w, item().raw)
    w.later(delay)
    for _ in range(40):
        reads += read_directly(w, item().raw)
        w.later(0.033)
    assert reads == 1 and len(w.view.green) == 1


def test_held_ctrl_c_never_confirms_a_second_equal_item(w, merchant):
    """The user is asked to press the key again. A key that is still held is no answer."""
    w.key("record_tab", merchant)
    w.copy(item().raw, (0, 0)), w.copy(item().raw, (1, 0))
    w.later(0.5)
    w.c.clipboard_changed(lambda: item().raw)
    assert "same text as another item" in w.message and len(w.view.green) == 1


@pytest.mark.parametrize("place", [OUTSIDE, (400, 190), (23 + 5 * 70 + 30, 216 + 8 * 70 + 30)])
def test_without_an_item_under_the_mouse_the_clipboard_is_not_read(w, merchant, place):
    """Beside the grid, above it and on an empty slot nothing can be recorded, so nothing is read."""
    w.key("record_tab", merchant)
    w.mouse = place
    w.later(1)
    assert read_directly(w, "a password") == 0
    assert "hold the mouse over an item" in w.message and not w.c.health.copy_ok


def test_moving_mouse_is_asked_to_wait_without_a_reading(w, merchant):
    w.key("record_tab", merchant)
    w.mouse = FIRST_SLOT
    w.c.mouse_tick()
    w.later(0.05)
    assert read_directly(w, item().raw) == 0 and "Hold the mouse still" in w.message
    w.later(0.2)  # so a quick second press counts
    assert read_directly(w, item().raw) == 1 and len(w.view.green) == 1


def test_locked_clipboard_was_not_read_so_the_next_press_counts(w, merchant):
    w.key("record_tab", merchant)
    point_at(w, 0)

    def locked():
        raise OSError

    w.c.clipboard_changed(locked)
    w.later(0.3)
    assert read_directly(w, item().raw) == 1 and len(w.view.green) == 1


def test_quick_copies_of_different_items_all_count(w, merchant):
    w.key("record_tab", merchant)
    for col in range(3):
        w.mouse = (23 + 70 * col + 30, 250)
        w.c.mouse_tick()
        w.later(0.2)
        w.c.clipboard_changed(lambda col=col: item(f"Glyph Scar{col} Sapphire").raw)
    assert len(w.view.green) == 3


def test_copy_right_after_calibrate_again(w, merchant, text_t):
    w.key("record_tab", merchant)
    w.c.calibrate_again()
    assert w.copy(text_t, (0, 0)) == 0 and w.c.health.problem is None
    w.mouse = OUTSIDE
    w.key("record_tab")
    assert w.c.flow.recorder.active


@pytest.mark.parametrize("seed", range(6))
def test_a_restless_player_never_causes_an_extra_reading(w, both, merchant, history, text_t, seed):
    """Anything in any order: one reading at most for each key press or Ctrl+C, and never an error."""
    chance, presses, copies, reads = random.Random(seed), 0, 0, []
    places = [OUTSIDE, FIRST_SLOT, (400, 190), (830, 190), (1100, 300), (450, 600)]
    texts = [text_t, item("Doom Loop Ruby", None).raw, "hello", ""]
    w.screen = merchant
    for _ in range(60):
        do = chance.choice(("read", "other", "click", "copy", "copy", "mouse", "mouse", "game", "screen", "again"))
        w.later(chance.choice((0.01, 0.2, 1, 30)))
        if do == "read":
            presses += 1
            w.c.key(chance.choice(("record_tab", "record_all", "check")))
        elif do == "other":
            w.c.key(chance.choice(("prices", "overlay")))
        elif do == "click":
            w.c.click(chance.choice(("record_tab", "record_all", "check", "prices", "overlay")))
        elif do == "copy":
            copies, text = copies + 1, chance.choice(texts)
            for _ in range(chance.randint(1, 4)):  # Windows repeats its notice
                w.c.clipboard_changed(lambda text=text: reads.append(1) or text)
                w.later(0.02)
        elif do == "mouse":
            w.mouse = chance.choice(places)
            w.c.mouse_tick()
        elif do == "game":
            w.game = chance.choice((GAME, GAME, None))
            w.c.game_tick()
        elif do == "screen":
            w.screen = chance.choice((both, merchant, history))
        else:
            w.c.calibrate_again()
        assert w.captures <= presses and len(reads) <= copies
        assert w.c.health.problem is None
    assert Store(w.store.path).data.items == w.store.data.items


def test_unfinished_recording_is_shown_after_a_restart(app, tmp_path):
    first = World(tmp_path / "data.json")
    first.store.data.round = Round("all", at(0))
    first.store.save()
    second = World(tmp_path / "data.json")
    assert second.message == "Press F10 to go on recording"
    assert second.bar.buttons["record_all"].property("state") == "running"


def test_endless_copied_text_is_ignored(w, merchant):
    w.key("record_tab", merchant)
    w.copy("Item Class: Jewels\n" + "(a)" * 100_000, (0, 0))
    assert "not an item" in w.c.health.last_copy


def test_price_list_saved_off_all_screens_opens_at_its_default(w):
    w.settings.prices_place = Rect(90000, 90000, 500, 500)
    w.key("prices")
    assert w.prices.rect_now == w.c._default_prices()


@pytest.mark.parametrize("action,names,end", [
    ("record_tab", ["Solo 7"], "Recording stopped"),
    ("record_all", [f"Solo {n}" for n in range(1, 8)] + ["Guild 1", "Guild 2", "Guild 3"], "All"),
])  # fmt: skip
def test_removing_the_last_open_tab_ends_the_recording(w, merchant, action, names, end):
    w.key(action, merchant)
    for name in names:
        w.c.skip(name)
    assert w.c.flow.mode is None and w.view is None and not w.overlay.isVisible()
    assert w.message.startswith(end) and w.bar.buttons[action].property("state") != "running"


def test_removing_another_tab_keeps_the_recording(w, merchant):
    w.key("record_all", merchant)
    w.c.skip("Solo 1")
    assert w.c.flow.mode == "all" and "F10" in w.message and w.bar.counter("record_all") == "9"


def test_removing_another_tab_keeps_recording_one_tab(w, merchant):
    w.key("record_tab", merchant)
    w.c.skip("Solo 1")
    assert w.c.flow.mode == "current" and "F8" in w.message


def test_copy_after_a_lost_calibration(w, merchant, text_t):
    w.key("record_tab", merchant)
    moved = Image.new("RGB", merchant.size)
    moved.paste(merchant, (3, 0))
    ImageDraw.Draw(moved).rectangle((300, 500, 600, 800), fill=(5, 5, 5))
    w.key("check", moved)
    w.copy(text_t, (0, 0))
    assert w.c.health.problem is None


def test_bar_follows_a_smaller_game_window(w, merchant):
    w.key("record_tab", merchant)
    w.game = GameWindow(0, 0, 1920, 1080)
    w.c.game_tick()
    place = w.bar.rect_on_screen()
    assert place.y + place.h <= 1080


# New prices after a check


def finished(w, merchant, keep=2):
    """A tab with two recorded items, just checked."""
    tab = few_items(merchant, keep)
    w.key("record_tab", tab)
    w.copy(item().raw, (0, 0))
    w.copy(item("Doom Loop Ruby").raw, (1, 0))
    w.mouse = OUTSIDE
    w.key("check", tab)
    assert w.view.red == ()


def test_price_is_updated_with_one_copy_after_a_check(w, merchant):
    finished(w, merchant)
    assert "New price?" in w.message
    assert w.copy(item(price="7 chaos").raw, (0, 0)) == 1
    assert w.store.data.items[0].item.price.amount == 7 and "new price 7 chaos" in w.message
    assert w.c.health.copy_ok


def test_prices_can_be_updated_only_for_a_while(w, merchant):
    finished(w, merchant)
    w.later(200)
    w.c.mouse_tick()
    assert w.copy(item(price="7 chaos").raw, (0, 0)) == 0 and not w.c.mouse_timer.isActive()


@pytest.mark.parametrize("leave", ["strip", "key", "overlay"])
def test_no_price_is_taken_after_leaving_the_tab(w, merchant, history, leave):
    finished(w, merchant)
    if leave == "strip":
        w.mouse = (500, 190)
        w.c.mouse_tick()
        assert "Paused" not in w.message
    elif leave == "key":
        w.key("check", history)
    else:
        w.key("overlay")
    assert w.copy(item(price="7 chaos").raw, (0, 0)) == 0
    assert w.store.data.items[0].item.price.amount == 10


def test_copies_beside_the_grid_are_left_alone_after_a_check(w, merchant):
    finished(w, merchant)
    before = w.message
    w.mouse = OUTSIDE
    w.copy(item(price="7 chaos").raw)
    assert w.message == before


# Reminder


def test_reminder_once_when_the_game_comes_back(w, history):
    w.key("check", history)
    assert w.store.data.sales_checked_at == w.now

    def come_back():
        w.game = None
        w.c.game_tick()
        w.game = GAME
        w.c.game_tick()

    come_back()
    assert "last checked" not in w.message
    w.later(9 * 3600)
    come_back()
    assert w.message == "Sales last checked 9 hours ago. Open Sales History, press F7"
    w.c._say("something else")
    come_back()
    assert w.message == "something else"


def test_reminder_can_be_switched_off(w, history):
    w.key("check", history)
    w.settings.remind_hours = 0
    w.game = None
    w.c.game_tick()
    w.later(99 * 3600)
    w.game = GAME
    w.c.game_tick()
    assert "last checked" not in w.message


def test_every_copy_gives_two_more_minutes(w, merchant):
    finished(w, merchant)
    for price in ("7 chaos", "8 chaos"):
        w.later(100)
        w.c.mouse_tick()
        assert w.copy(item(price=price).raw, (0, 0)) == 1
    assert w.store.data.items[0].item.price.amount == 8


def test_late_copy_is_not_read_even_before_the_next_tick(w, merchant):
    finished(w, merchant)
    w.later(200)
    assert read_directly(w, item(price="7 chaos").raw) == 0
    assert "New price?" not in w.c.bar.text


def read_directly(w, text):
    """A notice of the clipboard with no timer running before it."""
    reads = []
    w.c.clipboard_changed(lambda: reads.append(1) or text)
    return len(reads)


def test_offer_of_a_new_price_ends_with_the_time(w, merchant):
    finished(w, merchant)
    w.later(200)
    w.c.mouse_tick()
    assert "New price?" not in w.c.bar.text and w.c.bar.text


def test_copies_after_a_check_are_no_fault(w, merchant):
    finished(w, merchant)
    w.copy(item().raw, (0, 0))
    assert "price unchanged" in w.message and w.c.health.copy_ok
    before = w.message
    w.copy("some chat text", (0, 0))
    w.mouse = OUTSIDE
    w.copy("Item Class: Rings")
    assert w.message == before and w.c.health.copy_ok


def test_scrolled_list_hours_later_is_no_new_check(w, history, monkeypatch):
    w.key("check", history)
    first, real = w.now, app_module.read_history
    w.later(10 * 3600)
    monkeypatch.setattr(app_module, "read_history", lambda picture: replace(real(picture), at_top=False))
    w.key("check", history)
    assert w.store.data.sales_checked_at == first


def test_unfinished_check_is_no_check(w, history, monkeypatch):
    add = w.c.intake.add
    monkeypatch.setattr(w.c.intake, "add", lambda *a: replace(add(*a), status="more"))
    w.key("check", history)
    assert w.store.data.sales_checked_at is None


def test_no_reminder_while_recording(w, merchant, history):
    w.key("check", history)
    w.key("record_tab", few_items(merchant, 2))
    w.later(9 * 3600)
    w.game = None
    w.c.game_tick()
    w.game = GAME
    w.c.game_tick()
    assert "last checked" not in w.message


# The latest key counts


def lit(w):
    return [action for action, button in w.bar.buttons.items() if button.property("state") == "running"]


@pytest.mark.parametrize("running", ["record_tab", "record_all"])
def test_check_takes_over_from_a_recording(w, merchant, running):
    finished(w, merchant)
    tab = few_items(merchant, 2)
    w.key(running, tab)
    assert len(w.view.red) == 2 and lit(w) == [running]
    w.key("check", tab)
    assert w.view.red == () and len(w.view.green) == 2 and lit(w) == []
    w.copy(item(price="7 chaos").raw, (0, 0))
    assert "new price 7 chaos" in w.message


def test_record_tab_takes_over_from_record_all(w, merchant):
    tab = few_items(merchant, 2)
    w.key("record_all", tab)
    w.key("record_tab", tab)
    assert lit(w) == ["record_tab"] and w.view.bars == ()
    w.copy(item().raw, (0, 0))
    w.copy(item("Doom Loop Ruby").raw, (1, 0))
    assert w.c.flow.mode is None and lit(w) == []


def test_refused_check_ends_the_recording_too(w, merchant):
    """Otherwise the next copy would go to the recording that was left."""
    w.key("record_tab", merchant)
    w.mouse = FIRST_SLOT
    w.key("check")
    assert "Move the mouse off the grid" in w.message and lit(w) == [] and w.view.red == ()
    assert w.copy(item().raw, (0, 0)) == 0


def test_check_of_the_sales_list_ends_the_recording(w, merchant, history):
    w.key("record_all", merchant)
    w.key("check", history)
    assert w.overlay.labels and w.c.flow.mode is None and lit(w) == []


@pytest.mark.parametrize("action", ["prices", "overlay"])
def test_showing_and_hiding_ends_no_recording(w, merchant, action):
    w.key("record_all", merchant)
    w.key(action)
    w.key(action)
    assert w.c.flow.mode == "all" and lit(w) == ["record_all"]


KEYS = {"check": None, "record_tab": "current", "record_all": "all"}


@pytest.mark.parametrize("first", KEYS)
@pytest.mark.parametrize("second", KEYS)
def test_every_pair_of_keys(w, merchant, first, second):
    """One picture for each key, the second key decides, and the bar shows only its recording."""
    tab = few_items(merchant, 3)
    w.key(first, tab)
    w.copy(item().raw, (0, 0))
    w.mouse = OUTSIDE
    w.key(second)
    assert w.captures == 2 and w.c.flow.mode == KEYS[second]
    assert lit(w) == ([second] if KEYS[second] else [])
    assert bool(w.view.bars) == bool(w.bar.counter("record_all")) == (second == "record_all")
    started_again = first != second == "record_tab" or (first, second) == ("check", "record_all")
    assert len(w.view.green) == (0 if started_again else 1)
    assert w.store.data.items[0].item == item()


@pytest.mark.parametrize("second", ["check", "record_tab"])
def test_bar_button_of_the_ended_recording_stops_nothing(w, merchant, second):
    w.key("record_all", merchant)
    w.key(second)
    mode = w.c.flow.mode
    w.c.click("record_all")
    assert w.message == "Press F10 in the game" and w.c.flow.mode == mode


def test_hover_ends_the_recording_and_still_settles_its_row(w, merchant, history, img_c):
    name = "Chernobog's Pillar Blacksteel Tower Shield"
    stored(w, "Guild 3", name, "4 chaos", stat=SHIELD_STATS), stored(w, "Solo 5", name, "4 chaos", stat="9% Life")
    w.key("record_all", merchant)
    w.key("record_all", history)  # refused, but the labels are on the screen
    assert w.c.flow.mode == "all"
    row = next(x.row for x in w.overlay.labels if "CHERNOBOG" in x.row.name.upper())
    w.mouse = (1200, row.y + 10)
    w.key("check", with_popup(history, img_c))
    label = next(x for x in w.overlay.labels if "CHERNOBOG" in x.row.name.upper())
    assert (label.text, label.confirmed) == ("Guild 3", True) and w.c.flow.mode is None and lit(w) == []


@pytest.mark.parametrize("second,words", [("check", "Open a merchant tab or Sales History"),
                                          ("record_tab", "Open a merchant tab first")])  # fmt: skip
def test_key_with_nothing_open_ends_the_recording_and_says_what_to_open(w, merchant, second, words):
    w.key("record_all", merchant)
    w.key(second, Image.new("RGB", (2560, 1440)))
    assert w.message == words and w.c.flow.mode is None and w.view.red == w.view.bars == ()


def test_ended_recording_is_not_offered_after_a_restart(app, w, merchant):
    w.key("record_all", merchant)
    w.key("check")
    again = World(w.store.path)
    assert again.message == "" and lit(again) == []


def test_no_key_counts_while_the_game_is_away(w, merchant):
    """A key that reads nothing must not end anything either."""
    w.key("record_all", merchant)
    w.game = None
    w.key("check")
    assert w.c.flow.mode == "all" and w.captures == 1


@pytest.mark.parametrize("first", KEYS)
@pytest.mark.parametrize("second", KEYS)
@pytest.mark.parametrize("why", ["mouse", "closed"])
def test_no_copy_counts_after_a_refused_key(w, merchant, first, second, why):
    """The stash opens where the merchant was, so its items must not be taken for those of the tab."""
    w.key(first, few_items(merchant, 2))
    if why == "mouse":
        w.mouse = FIRST_SLOT
    w.key(second, Image.new("RGB", (2560, 1440)) if why == "closed" else None)
    assert w.view.red == w.view.green == ()
    assert w.copy(item().raw, (0, 0)) == 0 and all(i.item is None for i in w.store.data.items)
    assert lit(w) == ([second] if KEYS[second] and first != "check" and (first, second) != ("record_all", "record_tab")
                      else [])  # fmt: skip


def test_no_frames_stay_when_the_grid_was_lost(w, merchant):
    w.key("record_all", merchant)
    moved = Image.new("RGB", merchant.size)
    moved.paste(merchant, (3, 0))
    ImageDraw.Draw(moved).rectangle((300, 500, 700, 900), fill=(5, 5, 5))
    w.key("record_all", moved)
    w.key("check")
    assert w.c.flow.mode is None and not (w.view and (w.view.red or w.view.bars))


def test_key_ends_the_recording_even_if_the_picture_fails(w, merchant, monkeypatch):
    w.key("record_tab", merchant)
    monkeypatch.setattr(w.c, "_capture", lambda *_: (_ for _ in ()).throw(OSError()))
    w.key("check")
    assert w.c.flow.mode is None and lit(w) == [] and w.copy(item().raw, (0, 0)) == 0


@pytest.mark.parametrize("action", ["record_tab", "record_all"])
def test_no_copy_counts_after_a_click_on_stop(w, merchant, action):
    w.key(action, merchant)
    w.c.click(action)
    assert w.c.flow.mode is None and lit(w) == []
    assert w.copy(item().raw, (0, 0)) == 0 and not w.c.flow.recorder.active
