import logging
import time
from decimal import Decimal

import pytest
from helpers import at, item
from PIL import Image
from PySide6.QtCore import QEvent, QLockFile, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from ledger import NOTICE
from ledger.__main__ import App, main, set_up_log
from ledger.app import Health
from ledger.items import Price
from ledger.layout import Rect
from ledger.settings import GREEN, RED, load
from ledger.store import Sale, Store, StoredItem, Tab
from ledger.window import CornerPicker, PricesWindow, status


class FakeUser32:
    def __init__(self):
        self.keys = {}

    def RegisterHotKey(self, _window, number, _modifiers, key):  # noqa: N802
        self.keys[number] = key
        return 1

    def UnregisterHotKey(self, _window, number):  # noqa: N802
        self.keys.pop(number, None)
        return 1


def fill(store):
    for number, name in ((1, "Solo 1"), (2, "Solo 3"), (3, "Guild 1")):
        store.data.tabs.append(Tab(number, name, name.split()[0].upper(), at(0), number != 2, False))
    for number, (tab, state, price) in enumerate(
        ((1, "present", "10 chaos"), (1, "gone", "5 divine"), (3, "sold", "3 exalted"), (2, "present", None))
    ):
        name = store.data.tabs[tab - 1].name
        entry = item(f"Glyph Scar{number} Sapphire", price, f"{number + 3}% increased Life")
        gone = at(5) if state != "present" else None
        store.data.items.append(
            StoredItem(
                10 + number, tab, name, name.split()[0].upper(), number, 0, 1, 1, b"", entry, at(0), at(1), gone, state
            )
        )
    store.data.sales.append(
        Sale(
            20, "Glyph Scar2 Sapphire", False, Price(Decimal(3), "Exalted Orb"), False, False, at(4), "Guild 1",
            "GUILD", 12, "Name and price fit only this tab", False, True)
    )  # fmt: skip


@pytest.fixture
def store(tmp_path):
    store = Store(tmp_path / "data.json")
    fill(store)
    return store


@pytest.fixture
def prices(app, store):
    window = PricesWindow(store)
    yield window
    window.close_list()


@pytest.fixture
def program(app, tmp_path):
    started = []

    def start(filled=True):
        if filled:
            store = Store(tmp_path / "data.json")
            fill(store)
            store.save()
        started.append(App(tmp_path, FakeUser32()))
        return started[-1]

    yield start
    for program in started:
        program.stop()


def rows(table):
    model = range(table.rowCount())
    return [[table.item(r, c).text() for c in range(table.columnCount())] for r in model if not table.isRowHidden(r)]


# The price list


def test_prices_window_takes_no_focus(prices):
    flags = prices.windowFlags()
    assert flags & Qt.WindowType.WindowDoesNotAcceptFocus and flags & Qt.WindowType.WindowStaysOnTopHint


def test_prices_window_lists_and_filters(prices):
    prices.open_at(Rect(100, 100, 680, 900))
    table = prices.panel.table
    assert [r[0] for r in rows(table)] == ["Solo 1", "Solo 1", "Solo 3", "Guild 1"]
    assert rows(table)[0][1:5] == ["row 1, 1", "Glyph Scar0 Sapphire", "10 chaos", "in tab"]
    prices.panel.tab_filter.setCurrentText("Solo")
    assert len(rows(table)) == 3
    prices.panel.status_filter.setCurrentText("sold?")
    assert [r[2] for r in rows(table)] == ["Glyph Scar1 Sapphire"]


def test_sorting_by_price_is_by_number(prices, store):
    store.data.items[3].item = item("Zeal Scar Sapphire", "9 chaos")
    prices.refresh()
    prices.panel.table.sortItems(3)
    texts = [r[3] for r in rows(prices.panel.table)]
    assert texts.index("9 chaos") < texts.index("10 chaos")


def test_sums_are_shown(prices):
    prices.refresh()
    assert "10 chaos" in prices.panel.sums.text() and "3 exalted" in prices.panel.sums.text()


def test_selected_item_shows_stats(prices):
    prices.refresh()
    prices.panel.table.selectRow(0)
    assert "3% increased Life" in prices.panel.stats.text()


def test_mark_not_sold(prices, store):
    prices.refresh()
    prices.panel.table.selectRow(0)
    assert not prices.panel.not_sold.isEnabled()
    prices.panel.table.selectRow(1)
    assert prices.panel.not_sold.isEnabled()
    prices.panel.not_sold.click()
    assert store.data.items[1].state == "not_sold"
    assert Store(store.path).data.items[1].state == "not_sold"


def test_incomplete_tabs_are_named_on_top(prices):
    prices.refresh()
    assert "Solo 2, Solo 3" in prices.panel.notice.text()


def test_prices_place_and_dragging(prices):
    places = []
    prices.moved.connect(places.append)
    prices.open_at(Rect(100, 100, 600, 500))
    assert prices.rect_on_screen() == Rect(100, 100, 600, 500)
    QTest.qWait(450)
    assert places == []  # opening is not dragging
    prices.move(prices.x() + 50, prices.y() + 20)
    QTest.qWait(450)
    assert places == [Rect(150, 120, 600, 500)]


def test_prices_away_and_back(prices):
    prices.open_at(Rect(100, 100, 600, 500))
    prices.set_away(True)
    assert prices.is_open and not prices.isVisible()
    prices.set_away(False)
    assert prices.isVisible()
    prices.close()
    assert not prices.is_open
    prices.set_away(False)
    assert not prices.isVisible()


# The main window


def test_tabs_page(program):
    window = program().window
    window.refresh()
    shown = {r[0]: r[1:] for r in rows(window.tabs_table)}
    assert list(shown) == ["Solo 1", "Solo 2", "Solo 3", "Guild 1"]
    assert shown["Solo 1"][1] == "complete" and "not recorded" in shown["Solo 2"][1]
    assert "not complete" in shown["Solo 3"][1]


def test_skip_a_tab_that_does_not_exist(program, monkeypatch):
    p = program()
    p.window.refresh()
    p.window.tabs_table.selectRow(0)
    assert p.window.skip.isEnabled()  # it may have been renamed
    monkeypatch.setattr(QMessageBox, "question", lambda *_: QMessageBox.StandardButton.No)
    p.window.skip.click()
    assert not p.store.data.tabs[0].skipped
    monkeypatch.setattr(QMessageBox, "question", lambda *_: QMessageBox.StandardButton.Yes)
    p.window.skip.click()
    assert p.store.data.tabs[0].skipped and not any(i.tab_id == 1 and i.state == "present" for i in p.store.data.items)
    p.window.tabs_table.selectRow(1)
    p.window.skip.click()
    assert next(t for t in p.store.data.tabs if t.name == "Solo 2").skipped


def test_sales_page_and_start_again(program, monkeypatch):
    p = program()
    p.window.refresh()
    assert rows(p.window.sales_table)[0][:3] == ["Glyph Scar2 Sapphire", "3 exalted", "Guild 1"]
    monkeypatch.setattr(QMessageBox, "question", lambda *_: QMessageBox.StandardButton.Yes)
    called = []
    monkeypatch.setattr(p.controller.intake, "start_again", called.append)
    p.window.start_again.click()
    assert len(called) == 1


@pytest.mark.parametrize("answer,left", [("Yes", 0), ("No", 4)])
def test_new_league(program, monkeypatch, tmp_path, answer, left):
    p = program()
    monkeypatch.setattr(QMessageBox, "question", lambda *_: getattr(QMessageBox.StandardButton, answer))
    p.window.new_league.click()
    assert len(p.store.data.items) == left
    assert len(list(tmp_path.glob("data-*.json"))) == (1 if left == 0 else 0)


def test_look_is_changed_saved_and_reset(program, tmp_path):
    p = program()
    p.window.look_fields["red"].opacity.setValue(60)
    p.window.look_fields["green"].style.setCurrentText("Border")
    p.window.label_seconds.setValue(30)
    saved = load(tmp_path / "settings.json")
    assert (saved.red.opacity, saved.green.style, saved.label_seconds) == (60, "border", 30)
    p.window.reset_look.click()
    saved = load(tmp_path / "settings.json")
    assert (saved.red, saved.green, saved.label_seconds) == (RED, GREEN, 15)
    assert p.window.look_fields["red"].opacity.value() == RED.opacity


def test_key_is_changed(program, tmp_path):
    p = program()
    p.controller.front_changed.emit(True)
    assert p.window.change_key("check", "F4") == ""
    assert 0x73 in p.hotkeys._user32.keys.values() and 0x76 not in p.hotkeys._user32.keys.values()
    assert load(tmp_path / "settings.json").keys["check"] == "F4"


@pytest.mark.parametrize("keys", ["F8", "Ctrl+C", "A"])
def test_bad_key_is_refused(program, keys):
    p = program()
    assert p.window.change_key("check", keys) != ""
    assert p.settings.keys["check"] == "F7"


def test_reset_places(program):
    p = program()
    p.settings.bar_position, p.settings.bar_scale = (5, 5), 150
    p.window.reset_places.click()
    assert p.settings.bar_position is None and p.settings.bar_scale == 100


def test_first_start_shows_steps(program, monkeypatch):
    p = program(filled=False)
    window = p.window
    window.refresh()
    assert [done for done, _ in window.steps()] == [False, False, False] and not window.steps_label.isHidden()
    store = p.store
    store.data.tabs.append(Tab(1, "Solo 1", "SOLO", at(0), False, False))
    assert [done for done, _ in window.steps()] == [True, False, False]
    store.data.sales.append(Sale(2, "x", False, Price(Decimal(1), "Chaos Orb"), True, False, at(0), "UNKNOWN", None,
                                 None, "", False, False))  # fmt: skip
    store.data.tabs[0].complete = True
    window.refresh()
    assert all(done for done, _ in window.steps()) and window.steps_label.isHidden()


def test_window_states_the_notice(program):
    assert NOTICE in program().window.notice.text()


def test_calibration_page_offers_the_failed_picture(program):
    p = program()
    p.window.refresh()
    assert p.window.picker.isHidden()
    p.controller.failed_picture = Image.new("RGB", (2560, 1440))
    p.controller.health.calibration_problem = "The slots are not square"
    p.window.refresh()
    assert not p.window.picker.isHidden() and "not square" in p.window.calibration_text.text()
    p.window.use_corners.click()
    assert "Open a merchant tab" in p.window.calibration_text.text()  # an empty picture cannot be calibrated


def test_corner_picker_uses_picture_pixels(app):
    picker = CornerPicker()
    picker.set_picture(Image.new("RGB", (2560, 1440)))
    picker.resize(440, 540)
    start = picker.corners
    spot = picker.to_widget(start[0], start[1])
    for kind, to in ((QEvent.Type.MouseButtonPress, spot), (QEvent.Type.MouseMove, spot + QPointF(50, 50))):
        event = QMouseEvent(kind, to, to, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.NoModifier)
        QApplication.sendEvent(picker, event)
    assert picker.corners[0] > start[0] + 50 and picker.corners[2:] == start[2:]
    dragged = picker.corners
    QTest.keyClick(picker, Qt.Key.Key_Left)
    assert picker.corners == (dragged[0] - 1, *dragged[1:])


# Status


@pytest.mark.parametrize("health,name,hint", [
    (Health(game_found=False), "Game", "Windowed Fullscreen"),
    (Health(key_problems={"check": "F7 is used by another program"}), "Keys", "Look and keys"),
    (Health(ocr_ok=False), "Text recognition", "English"),
    (Health(calibration_problem="The slots are not square"), "Calibration", "not square"),
    (Health(problem="12:00:00 PermissionError"), "Last problem", "PermissionError"),
    (Health(last_copy="12:00:00 not recorded, see the bar", copy_ok=False), "Last Ctrl+C", "Ctrl+Alt+C"),
])  # fmt: skip
def test_status_names_each_problem(health, name, hint):
    line = next(x for x in status(health) if x.name == name)
    assert not line.ok and hint.lower() in line.text.lower()


def test_status_all_good():
    assert all(line.ok for line in status(Health(game_found=True)))


# Start, tray icon, log and end


def test_second_start_opens_the_first(program, tmp_path):
    p = program()
    p.window.hide()
    assert main(tmp_path) == 0
    assert (tmp_path / "show").exists()
    p.look_for_second_start()
    assert p.window.isVisible() and not (tmp_path / "show").exists()


def test_tray_entries(program):
    p = program()
    names = [a.text() for a in p.tray.contextMenu().actions() if a.text()]
    assert names == ["Open", "Recorded prices", "Open data folder", "Quit"]
    p.tray.contextMenu().actions()[1].trigger()
    assert p.prices.is_open


def test_closing_the_window_keeps_the_app(program):
    p = program()
    p.window.show()
    p.window.close()
    assert not p.window.isVisible() and not p.stopped


def test_quit_saves_and_frees_keys(program, tmp_path):
    p = program()
    p.controller.front_changed.emit(True)
    assert len(p.hotkeys._user32.keys) == 5
    p.settings.bar_scale = 130
    p.stop()
    assert p.hotkeys._user32.keys == {} and load(tmp_path / "settings.json").bar_scale == 130
    assert App(tmp_path, FakeUser32()).stop() is None  # the lock is free again


def test_damaged_data_is_explained(app, tmp_path, monkeypatch):
    (tmp_path / "data.json").write_text("{", "utf-8")
    shown = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *a: shown.append(a[2]))
    assert main(tmp_path) == 1
    assert "data.json" in shown[0] and (tmp_path / "data.json").read_text("utf-8") == "{"


def test_log_is_bounded_and_private(program, tmp_path):
    p = program()
    handler = next(h for h in logging.getLogger("ledger").handlers if hasattr(h, "maxBytes"))
    assert handler.maxBytes <= 1_000_000 and handler.backupCount <= 2
    p.controller.failed(ValueError("Glyph Scar Sapphire 10 chaos"))
    p.controller._note_copy("recorded")
    text = (tmp_path / "ledger.log").read_text("utf-8")
    assert "ValueError" in text and "recorded" in text and "Glyph" not in text and "chaos" not in text


def test_log_is_set_up_once(tmp_path):
    first = set_up_log(tmp_path)
    second = set_up_log(tmp_path)
    assert logging.getLogger("ledger").handlers.count(second) == 1 and first not in logging.getLogger("ledger").handlers
    second.close()
    logging.getLogger("ledger").removeHandler(second)


def test_long_list_is_refreshed_quickly(prices, store):
    store.data.items *= 200
    prices.open_at(Rect(100, 100, 680, 900))
    start = time.perf_counter()
    prices.refresh()
    assert time.perf_counter() - start < 0.5


def test_quit_works_although_saving_fails(program, monkeypatch, tmp_path):
    p = program()
    for part in (p.store, p):
        monkeypatch.setattr(part, "save" if part is p.store else "save_settings", lambda: 1 / 0)
    ended = []
    monkeypatch.setattr(QApplication, "quit", lambda: ended.append(1))
    p.quit()
    assert ended and "ZeroDivisionError" in (tmp_path / "ledger.log").read_text("utf-8")
    lock = QLockFile(str(tmp_path / "lock"))
    assert lock.tryLock(0)
    lock.unlock()
