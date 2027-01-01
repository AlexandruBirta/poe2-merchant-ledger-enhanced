import logging
import re
import sys
import time
from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from helpers import at, full_screen, item
from PIL import Image
from PySide6.QtCore import QEvent, QLockFile, QPoint, QPointF, QSize, Qt
from PySide6.QtGui import QColor, QKeySequence, QMouseEvent, QPixmap, QScreen, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QColorDialog,
    QComboBox,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTableWidget,
)
from test_overlay import contrast

from ledger import NOTICE, __version__, autostart
from ledger.__main__ import App, main, set_up_log
from ledger.app import Health
from ledger.items import Price
from ledger.layout import PRICES_AREA, Rect
from ledger.main_window import PAGES
from ledger.overlay import COLOURS
from ledger.settings import DEFAULT_KEYS, GREEN, PRICES_SIZES, RED, SIZES, load
from ledger.store import Sale, Store, StoredItem, StoreError, Tab
from ledger.theme import ASSETS, CARD, MUTED, PANEL, STYLE, SURFACE, TEXT, TEXT_SIZE, style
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
    assert rows(table)[0][1:5] == ["row 1, column 1", "Glyph Scar0 Sapphire", "10 chaos", "in tab"]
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
    monkeypatch.setattr(p.controller.intake, "start_again", lambda: called.append(1))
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
    p.window.look_fields["green"].shape.setCurrentText("Border")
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


@pytest.mark.parametrize("keys", ["Ctrl+C", "A", ""])
def test_bad_key_is_refused(program, keys):
    p = program()
    assert p.window.change_key("check", keys) != ""
    assert p.settings.keys["check"] == "F7"


def test_reset_places(program):
    p = program()
    p.settings.bar_position, p.settings.bar_scale = (5, 5), 150
    p.window.reset_places.click()
    assert p.settings.bar_position is None and p.settings.bar_scale == 100


def test_home_leads_through_the_setup(program):
    p = program(filled=False)
    p.window.refresh()
    assert p.window.step_title.text() == "Set the starting point" and not p.window.setup.isHidden()
    p.store.data.sales.append(Sale(2, "x", False, Price(Decimal(1), "Chaos Orb"), True, False, at(0), "UNKNOWN", None,
                                   None, "", False, False))  # fmt: skip
    p.store.data.tabs.append(Tab(1, "Solo 1", "SOLO", at(0), True, False))
    p.window.refresh()
    assert p.window.step_title.text() == "You are all set" and p.window.setup.isHidden()


def test_home_shows_what_was_sold_from_where(program):
    window = program().window
    window.refresh()
    assert window.earned["GUILD"].text() == "3 exalted" and window.earned["SOLO"].text() == "Nothing yet"


def test_home_says_what_is_read(program):
    text = program().window.reads.text()
    assert "once" in text and "Ctrl+C" in text and "this PC" in text


def test_sidebar_opens_every_page(program):
    window = program().window
    assert [b.text() for b in window.nav.buttons()] == ["Home", "Items", "Sales", "Payout", "Settings", "Help"]
    for number, button in enumerate(window.nav.buttons()):
        button.click()
        assert window.pages.currentIndex() == number


def test_help_is_marked_when_something_is_wrong(program):
    p = program()
    p.controller.health.game_found = True
    p.window.refresh()
    assert p.window.nav.buttons()[5].property("alert") is False
    p.controller.health.calibration_problem = "The slots are not square"
    p.window.refresh()
    assert p.window.nav.buttons()[5].property("alert") is True


def more_sales(store):
    for number, (name, label, group, baseline) in enumerate((
        ("Doom Ring", "HOVER", None, False), ("Old Ring", "HOVER", None, True), ("Doom Loop", "Solo 1", "SOLO", False),
    )):  # fmt: skip
        store.data.sales.append(Sale(30 + number, name, False, Price(Decimal(1), "Chaos Orb"), baseline, False, at(4),
                                     label, group, None, "why", False, False))  # fmt: skip


@pytest.mark.parametrize("choice,search,names", [
    ("All sales", "", ["Glyph Scar2 Sapphire", "Doom Ring", "Old Ring", "Doom Loop"]),
    ("Needs a hover", "", ["Doom Ring"]),
    ("Solo", "", ["Doom Loop"]),
    ("Guild", "", ["Glyph Scar2 Sapphire"]),
    ("All sales", "doom", ["Doom Ring", "Doom Loop"]),
])  # fmt: skip
def test_sales_filter_and_search(program, choice, search, names):
    p = program()
    more_sales(p.store)
    p.window.refresh()
    p.window.sales_filter.setCurrentText(choice)
    p.window.sales_search.setText(search)
    assert [r[0] for r in rows(p.window.sales_table)] == names


def test_items_search(program):
    window = program().window
    window.refresh()
    window.panel.search.setText("scar1")
    assert [r[2] for r in rows(window.panel.table)] == ["Glyph Scar1 Sapphire"]


def test_item_text_is_never_shown_as_html(program):
    p = program()
    p.store.data.items[0].item = item("Glyph <img src=x>", stat="<b>bold</b>")
    p.window.refresh()
    p.window.panel.table.selectRow(0)
    assert p.window.panel.stats.textFormat() == Qt.TextFormat.PlainText and "<b>" in p.window.panel.stats.text()


def test_every_control_has_a_name_for_screen_readers(program):
    window = program().window
    for kind in (QPushButton, QComboBox, QLineEdit, QTableWidget):
        for control in window.findChildren(kind):
            if control.parent() and not control.objectName().startswith("qt_"):
                text = control.text() if kind is QPushButton else ""
                assert text or control.accessibleName(), control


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
    (Health(key_problems={"check": "F7 is used by another program"}), "Keys", "Settings"),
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
    first = QLockFile(str(tmp_path / "lock"))  # held by the running app
    assert first.tryLock(0)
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


def test_tables_fill_their_page(program):
    window = program().window
    window.show()
    for number, table in ((1, window.tabs_table), (2, window.sales_table)):
        window.nav.button(number).click()
        window.refresh()
        QApplication.processEvents()
        assert abs(table.horizontalHeader().length() - table.viewport().width()) <= 2


# Calibration by hand


def test_corners_set_by_hand_are_used(program, img_solo7):
    p = program()
    p.controller.failed_picture = full_screen(img_solo7)
    p.controller.health.calibration_problem = "The slots are not square"
    p.window.refresh()
    p.window.picker.corners = (23, 216, 863, 1056)
    p.window.use_corners.click()
    assert p.controller.health.calibration_problem is None and "Done" in p.window.calibration_text.text()
    p.window.refresh()
    assert p.window.picker.isHidden()


@pytest.mark.parametrize(
    "corners", [(23, 216, 23, 216), (863, 1056, 23, 216), (23, 216, 30, 223), (23, 216, 25000, 25000)]
)
def test_impossible_corners_are_refused_at_once(program, img_solo7, corners):
    p = program()
    p.controller.failed_picture = full_screen(img_solo7)
    p.controller.health.calibration_problem = "The slots are not square"
    p.window.refresh()
    p.window.picker.corners = corners
    start = time.perf_counter()
    p.window.use_corners.click()
    assert "These corners do not fit" in p.window.calibration_text.text()
    assert time.perf_counter() - start < 1


def test_corner_picker_draws_the_picture_and_the_frame(app):
    picker = CornerPicker()
    picker.resize(440, 540)
    assert picker.grab().toImage().pixelColor(5, 5).name() != "#3060a0"  # no picture yet
    picker.set_picture(Image.new("RGB", (2560, 1440), "#3060A0"))
    drawn = picker.grab().toImage()
    corner = picker.to_widget(*picker.corners[:2]).toPoint()
    assert drawn.pixelColor(5, 5).name() == "#3060a0"
    near = [drawn.pixelColor(corner.x() + n, corner.y() + 30) for n in (-1, 0, 1)]
    assert any(c.red() > c.blue() for c in near)  # the yellow frame


# Colours, sorting, pages


@pytest.mark.parametrize("chosen,kept", [("#123456", "#123456"), ("", RED.colour)])
def test_colour_is_picked_or_left(program, monkeypatch, chosen, kept):
    p = program()
    monkeypatch.setattr(QColorDialog, "getColor", lambda *_: QColor(chosen) if chosen else QColor())
    p.window.look_fields["red"].colour.click()
    assert p.settings.red.colour == kept


def test_preview_shows_the_chosen_look(program):
    p = program()
    before = p.window.preview.grab().toImage()
    p.settings.red = replace(p.settings.red, colour="#0000FF")
    after = p.window.preview.grab().toImage()
    assert before.pixelColor(1, 35).red() > before.pixelColor(1, 35).blue()
    assert after.pixelColor(1, 35).blue() > after.pixelColor(1, 35).red()


def test_price_list_stays_sorted_as_chosen(prices):
    prices.panel.table.sortItems(3, Qt.SortOrder.DescendingOrder)
    chosen = rows(prices.panel.table)
    prices.refresh()
    assert rows(prices.panel.table) == chosen


def test_price_list_hidden_with_the_game_opens_with_one_click(program):
    p = program()
    p.controller.key("prices")
    p.prices.set_away(True)
    p.controller.key("prices")
    assert p.prices.is_open and p.prices.isVisible()


def test_messages_name_pages_that_exist(program):
    p = program()
    p.controller.failed(ValueError())
    assert "See Help" in p.bar.text


# Start


def test_start_opens_the_window_and_runs(app, tmp_path, monkeypatch):
    running = []
    monkeypatch.setattr(
        "ledger.__main__.App", lambda folder, **more: running.append(App(folder, FakeUser32(), **more)) or running[0]
    )
    monkeypatch.setattr(QApplication, "exec", lambda *_: 0)
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    assert main(tmp_path) == 0
    try:
        assert running[0].window.isVisible() and running[0].tray.isVisible()
        assert not QLockFile(str(tmp_path / "lock")).tryLock(0)
        sys.excepthook(ValueError, ValueError("Glyph Scar"), None)
        assert "ValueError" in running[0].controller.health.problem
    finally:
        running[0].stop()


def test_two_quick_starts_never_run_both(app, tmp_path, monkeypatch):
    """A second start while the first one is still loading."""
    started = []

    def slow_app(folder, **more):
        started.append(1)
        if len(started) == 1:
            main(tmp_path)
        raise StoreError("enough")

    monkeypatch.setattr("ledger.__main__.App", slow_app)
    monkeypatch.setattr(QMessageBox, "critical", lambda *a: None)
    main(tmp_path)
    assert started == [1]


def test_damaged_data_names_both_files(app, tmp_path, monkeypatch):
    for name in ("data.json", "data.json.bak"):
        (tmp_path / name).write_text("{", "utf-8")
    shown = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *a: shown.append(a[2]))
    assert main(tmp_path) == 1
    assert "data.json.bak" in shown[0]


def test_use_of_the_older_copy_is_told(program, tmp_path, monkeypatch):
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: shown.append(a[2]))
    fill(store := Store(tmp_path / "data.json"))
    store.save()
    store.save()
    (tmp_path / "data.json").write_text("{", "utf-8")
    program(filled=False).start()
    assert len(shown) == 1 and "data-damaged.json" in shown[0]


def test_any_error_at_the_start_is_shown(app, tmp_path, monkeypatch):
    def broken(*_, **__):
        raise RuntimeError("Glyph Scar")

    shown = []
    monkeypatch.setattr("ledger.__main__.App", broken)
    monkeypatch.setattr(QMessageBox, "critical", lambda *a: shown.append(a[2]))
    assert main(tmp_path) == 1
    assert "RuntimeError" in shown[0]
    assert QLockFile(str(tmp_path / "lock")).tryLock(0)


# Look


def test_nothing_is_framed_at_the_start(program):
    """The yellow frame is for the keyboard. Shown on a page button it looks like a warning."""
    window = program().window
    window.show()
    window.activateWindow()
    QApplication.processEvents()
    assert window.focusWidget() not in window.nav.buttons()
    window.nav.button(1).click()
    assert window.focusWidget() not in window.nav.buttons()


def test_sales_have_the_same_labels_as_in_the_game(program):
    window = program().window
    window.show()
    window.open_page("Sales")
    window.refresh()
    QApplication.processEvents()
    table = window.sales_table
    place = table.visualItemRect(table.item(0, 2))
    picture = table.viewport().grab().toImage()
    middle = place.center().y()
    colours = [picture.pixelColor(x, middle).name().upper() for x in range(place.left(), place.right())]
    assert colours.count(COLOURS["GUILD"]) > 10
    assert colours[0] != COLOURS["GUILD"] and colours[-1] != COLOURS["GUILD"]  # a label, not a filled cell
    assert picture.pixelColor(place.center().x(), place.top()).name().upper() != COLOURS["GUILD"]


def test_all_pictures_of_the_style_exist():
    pictures = re.findall(r'url\("([^"]+)"\)', STYLE)
    assert len(pictures) >= 4 and all(Path(p).is_file() for p in pictures)


def test_home_tells_everything_the_app_looks_at(program):
    """GGG's rule: the user must be aware of what is read and what for."""
    window = program().window
    told = window.reads.text()
    for part in ("once for each key", "once for each Ctrl+C", "mouse is over an item", "which window is in front"):
        assert part in told, part
    assert "not saved" in told and "only on this PC" in told
    window.show()
    assert window.notice.isVisible() and window.notice.text() == NOTICE


def test_version_is_shown(program):
    assert __version__ in program().window.version.text()


def test_smallest_window_cuts_nothing_off_at_the_side(program):
    window = program().window
    window.show()
    window.resize(window.minimumSize())
    for number in range(window.pages.count()):
        window.pages.setCurrentIndex(number)
        QApplication.processEvents()
        page = window.pages.widget(number)
        areas = [page] if isinstance(page, QScrollArea) else page.findChildren(QScrollArea)
        assert all(area.horizontalScrollBar().maximum() == 0 for area in areas), number


def test_solved_key_problem_leaves_the_help_page(program):
    p = program()
    p.controller.set_key_problem("check", "F7 is used by another program")
    assert p.window.change_key("check", "F9") == ""
    assert not any(p.controller.health.key_problems.values())


def test_choice_follows_the_item_not_the_row(program):
    p = program()
    panel = p.window.panel
    panel.table.selectRow(0)
    chosen = panel._chosen_id()
    p.store.data.items = [i for i in p.store.data.items if i.id != chosen]
    panel.refresh()
    assert panel._chosen_id() is None and not panel.not_sold.isEnabled()


def test_hidden_item_is_not_chosen(program):
    panel = program().window.panel
    panel.table.selectRow(0)
    panel.search.setText("no such item")
    assert panel._chosen_id() is None and not panel.not_sold.isEnabled()


# Payout


def test_payout_page_pays_and_undoes(program, monkeypatch):
    p = program()
    monkeypatch.setattr(QMessageBox, "question", lambda *_: QMessageBox.StandardButton.Yes)
    window = p.window
    window.refresh()
    assert window.payout_total.text() == "3 exalted" and rows(window.payout_tabs) == [["Guild 1", "1", "3 exalted"]]
    window.people.setValue(2)
    assert "1 exalted each" in window.payout_split.text() and "1 exalted left" in window.payout_split.text()
    assert p.settings.people == 2
    window.copy_report.click()
    assert "Total: 3 exalted" in QApplication.clipboard().text()
    window.pay.click()
    assert p.store.data.sales[0].paid_at and window.payout_total.text() == "Nothing to pay out"
    assert not window.pay.isEnabled() and len(rows(window.payout_history)) == 1
    window.undo_pay.click()
    assert p.store.data.sales[0].paid_at is None and window.payout_total.text() == "3 exalted"
    assert not window.undo_pay.isEnabled()


def test_payout_needs_a_yes(program, monkeypatch):
    p = program()
    monkeypatch.setattr(QMessageBox, "question", lambda *_: QMessageBox.StandardButton.No)
    p.window.refresh()
    p.window.pay.click()
    assert p.store.data.sales[0].paid_at is None


def test_home_names_what_is_not_paid_out(program):
    window = program().window
    window.refresh()
    assert window.unpaid.text() == "Not paid out yet: 3 exalted"


def test_new_league_warns_about_open_payouts(program, monkeypatch):
    p, asked = program(), []
    monkeypatch.setattr(QMessageBox, "question", lambda *parts: asked.append(parts[2]) or QMessageBox.StandardButton.No)
    p.window.new_league.click()
    assert "3 exalted" in asked[0]


# Smaller helpers


def test_shown_sales_are_copied_as_a_table(program):
    p = program()
    more_sales(p.store)
    p.window.refresh()
    p.window.sales_filter.setCurrentText("Guild")
    p.window.copy_sales.click()
    lines = [line.split("\t") for line in QApplication.clipboard().text().splitlines()]
    assert lines[0] == ["Item", "Amount", "Currency", "From", "First seen", "Paid out"]
    assert len(lines) == 2 and lines[1][:4] == ["Glyph Scar2 Sapphire", "3", "exalted", "Guild 1"]


def test_days_since_listing(program):
    p = program()
    for entry in p.store.data.items:
        entry.listed_at = datetime.now().astimezone() - timedelta(days=5, hours=1)
    p.window.refresh()
    table = p.window.panel.table
    assert {r[1]: r[6] for r in rows(table)}["row 1, column 1"] == "5 days"
    assert not table.isColumnHidden(6) and p.prices.panel.table.isColumnHidden(6)


def test_start_with_windows(program):
    p = program()
    p.window.refresh()
    assert not p.window.with_windows.isChecked() and not autostart.is_on()
    p.window.with_windows.click()
    command = autostart._run_key().value(autostart.NAME)
    assert autostart.is_on() and command.endswith('start.bat" tray')
    assert autostart.START.is_file()
    p.window.with_windows.click()
    assert not autostart.is_on()


@pytest.mark.parametrize("arguments,opens", [(["ledger"], True), (["ledger", "tray"], False)])
def test_start_with_windows_stays_in_the_tray(app, tmp_path, monkeypatch, arguments, opens):
    shown = []
    monkeypatch.setattr(sys, "argv", arguments)
    monkeypatch.setattr(App, "start", lambda self, tray=False: shown.append(not tray) or self.stop())
    monkeypatch.setattr(QApplication, "exec", lambda *_: 0)
    assert main(tmp_path) == 0 and shown == [opens]


def test_nothing_overlaps_on_the_payout_page_in_the_smallest_window(program):
    p = program()
    p.window.show()
    p.window.open_page("Payout")
    p.window.payout_notes.setText("one\ntwo\nthree")
    p.window.payout_notes.setVisible(True)
    p.window.resize(p.window.minimumSize())
    QApplication.processEvents()
    assert p.window.people.geometry().bottom() < p.window.copy_report.geometry().top()
    assert p.window.payout_notes.geometry().bottom() < p.window.people.geometry().top()


def test_a_sale_found_while_the_question_is_open_is_not_paid(program, monkeypatch):
    p = program()
    p.window.refresh()

    def answer_late(*_):
        late = Sale(90, "Late Ring", False, Price(Decimal(9), "Chaos Orb"), False, False, at(9), "Guild 1", "GUILD",
                    None, "", False, False)  # fmt: skip
        p.store.data.sales.insert(0, late)
        return QMessageBox.StandardButton.Yes

    monkeypatch.setattr(QMessageBox, "question", answer_late)
    p.window.pay.click()
    assert p.window.payout_total.text() == "9 chaos"


# Readable at 2560 x 1440 without Windows scaling


def test_text_is_large_and_bright_enough(app):
    assert app.font().pixelSize() >= 16
    sizes = [int(size) for size in re.findall(r"font-size: (\d+)px", STYLE)]
    assert sizes and min(sizes) >= app.font().pixelSize()
    assert all(contrast(front, back) >= 7 for front in (TEXT, MUTED) for back in (PANEL, CARD, SURFACE))


def test_rows_have_room_for_their_text(program):
    window = program().window
    for table in (window.tabs_table, window.sales_table, window.panel.table, window.payout_tabs):
        assert table.verticalHeader().defaultSectionSize() >= table.fontMetrics().height() + 8


def test_price_list_beside_the_game_shows_whole_names(program):
    p = program()
    p.store.data.items[0].item = replace(p.store.data.items[0].item, name="Ventor's Gamble Gold Ring")
    p.prices.open_at(PRICES_AREA)
    p.prices.refresh()
    QApplication.processEvents()
    table = p.prices.panel.table
    assert table.columnWidth(2) >= table.sizeHintForColumn(2)
    table.selectRow(0)
    assert "As of 01 Jan" in p.prices.panel.stats.text()  # the column has no room there


def test_window_is_never_larger_than_the_screen(program):
    window = program().window
    room = window.screen().availableSize()
    assert window.minimumWidth() <= 1080 and window.width() <= max(room.width(), 1080)
    assert window.height() <= room.height()


def test_start_entry_of_another_folder_does_not_count(program):
    autostart._run_key().setValue(autostart.NAME, '"D:\\old\\start.bat" tray')
    p = program()
    p.window.refresh()
    assert not p.window.with_windows.isChecked()
    p.window.with_windows.click()
    assert str(autostart.START) in autostart._run_key().value(autostart.NAME)


def test_window_fits_a_small_screen_with_scaling(program, monkeypatch):
    """1920x1080 at 150 %, without the taskbar."""
    monkeypatch.setattr(QScreen, "availableSize", lambda _: QSize(1280, 672))
    window = program().window
    assert window.height() + 35 <= 672 and window.minimumHeight() + 35 <= 672


def test_cut_off_text_in_the_sales_table_has_a_tooltip(program):
    window = program().window
    window.refresh()
    for column in (0, 3):
        cell = window.sales_table.item(0, column)
        assert cell.toolTip() == cell.text()


def test_undo_question_promises_no_amount(program, monkeypatch):
    """A paid sale may have lost its guild label since."""
    p = program()
    asked = []
    monkeypatch.setattr(QMessageBox, "question", lambda *a: asked.append(a[2]) or QMessageBox.StandardButton.Yes)
    p.window.refresh()
    p.window.pay.click()
    p.window.undo_pay.click()
    assert "guild sales" in asked[1] and "count as not paid out" in asked[1]


# Comfortable keys


def press(window, action, keys):
    """As if the key was typed into its field."""
    window.key_fields[action].setKeySequence(QKeySequence(keys))
    window.key_fields[action].editingFinished.emit()


def test_key_in_use_is_swapped(program, tmp_path):
    p = program()
    p.controller.front_changed.emit(True)
    press(p.window, "check", "F8")
    assert "Record tab is now F7" in p.window.key_message.text()
    shown = {action: field.keySequence().toString() for action, field in p.window.key_fields.items()}
    assert shown == p.settings.keys == load(tmp_path / "settings.json").keys
    assert (shown["check"], shown["record_tab"]) == ("F8", "F7")
    registered = {action: p.hotkeys._user32.keys[number] for action, number in p.hotkeys.numbers.items()}
    assert (registered["check"], registered["record_tab"]) == (0x77, 0x76)
    assert "F8" in p.controller.bar.buttons["check"].toolTip()


def test_message_about_a_key_goes_away(program):
    window = program().window
    press(window, "check", "A")
    assert "cannot be used" in window.key_message.text()
    press(window, "check", "F4")
    assert window.key_message.text() == "" and window.key_message.isHidden()


def test_keys_are_reset(program, tmp_path):
    p = program()
    p.controller.front_changed.emit(True)
    press(p.window, "check", "Ctrl+K")
    press(p.window, "prices", "F2")
    p.window.reset_keys.click()
    assert p.settings.keys == DEFAULT_KEYS == load(tmp_path / "settings.json").keys
    assert p.window.key_fields["check"].keySequence().toString() == "F7"
    assert sorted(p.hotkeys._user32.keys.values()) == [0x72, 0x76, 0x77, 0x79, 0x7A]


def test_problem_is_shown_beside_its_key(program):
    p = program()
    p.window.show()
    p.window.open_page("Settings")
    p.controller.set_key_problem("prices", "F11 is used by another program")
    p.window.refresh()
    assert p.window.key_problems["prices"].text() == "F11 is used by another program"
    assert p.window.key_problems["prices"].isVisible() and not p.window.key_problems["check"].isVisible()
    press(p.window, "prices", "F2")
    assert not p.window.key_problems["prices"].isVisible()


def test_every_key_field_explains_itself(program):
    window = program().window
    assert all(field.toolTip() for field in window.key_fields.values())


# Sizes


def test_style_grows_with_the_size():
    def sizes(text):
        return [int(n) for n in re.findall(r"font-size: (\d+)px", text)]

    assert style(100) == STYLE
    assert sizes(style(150)) == [round(n * 1.5) for n in sizes(STYLE)]
    assert "border: 1px" in style(150) and len(re.findall("url", style(150))) == len(re.findall("url", STYLE))


def text_size(widget):
    widget.ensurePolished()
    return widget.fontInfo().pixelSize()


@pytest.mark.parametrize("size", SIZES)
def test_window_size_is_used_at_once_and_after_a_restart(program, tmp_path, size):
    window = program().window
    window.show()
    window.window_size.setCurrentIndex(window.window_size.findData(size))
    QApplication.processEvents()
    wanted = round(TEXT_SIZE * size / 100)
    assert load(tmp_path / "settings.json").window_size == size
    again = program().window
    again.show()
    for shown in (window, again):
        assert text_size(shown.summary) == text_size(shown.sales_table) == text_size(shown.nav.button(0)) == wanted
        rows_ = shown.sales_table.verticalHeader().defaultSectionSize()
        assert rows_ >= shown.sales_table.fontMetrics().height() + 6
        assert shown.sales_table.rowHeight(0) == rows_
    assert again.window_size.currentData() == size


@pytest.mark.parametrize("size", SIZES)
def test_nothing_is_cut_off_at_any_size(program, size, monkeypatch):
    monkeypatch.setattr(QScreen, "availableSize", lambda _: QSize(2560, 1392))
    p = program()
    window = p.window
    window.show()
    window.window_size.setCurrentIndex(window.window_size.findData(size))
    window.resize(window.minimumSize())
    for name in PAGES:
        window.open_page(name)
        QApplication.processEvents()
        page = window.pages.currentWidget()
        areas = [page] if isinstance(page, QScrollArea) else page.findChildren(QScrollArea)
        assert all(area.horizontalScrollBar().maximum() == 0 for area in areas), name
        buttons = [b for b in page.findChildren(QPushButton) if b.isVisible()]
        assert all(b.width() >= b.minimumSizeHint().width() for b in buttons), name
    assert window.width() == window.minimumWidth()  # nothing pushed it wider
    names = [*window.nav.buttons(), window.version, window.game_state]
    assert all(part.width() >= part.minimumSizeHint().width() for part in names)


def test_window_size_with_the_keyboard(program):
    window = program().window
    window.show()
    window.activateWindow()
    QApplication.processEvents()
    for keys, steps in ((QKeySequence.StandardKey.ZoomIn, 9), (QKeySequence.StandardKey.ZoomOut, 9)):
        for _ in range(steps):
            QTest.keySequence(window, QKeySequence(keys))
        assert window.settings.window_size == (max(SIZES) if keys == QKeySequence.StandardKey.ZoomIn else min(SIZES))
    QTest.keySequence(window, QKeySequence("Ctrl+0"))
    assert window.settings.window_size == 100 == window.window_size.currentData()
    QTest.keySequence(window, QKeySequence("Ctrl+="))  # the plus key without Shift
    assert window.settings.window_size == 110


def test_price_list_has_its_own_size(program, tmp_path):
    p = program()
    p.prices.open_at(PRICES_AREA)
    table = p.prices.panel.table
    p.window.prices_size.setCurrentIndex(p.window.prices_size.findData(125))
    QApplication.processEvents()
    assert text_size(table) == round(TEXT_SIZE * 1.25) and text_size(p.window.summary) == TEXT_SIZE
    assert load(tmp_path / "settings.json").prices_size == 125
    p.window.window_size.setCurrentIndex(p.window.window_size.findData(80))
    QApplication.processEvents()
    assert text_size(table) == round(TEXT_SIZE * 1.25)
    assert p.prices.rect_on_screen().w == PRICES_AREA.w  # it covers no more of the game
    assert table.item(0, 2).toolTip() == table.item(0, 2).text()  # a long name may be cut off now


def test_bar_keeps_its_size(program):
    p = program()
    before = text_size(p.bar.buttons["check"])
    p.window.window_size.setCurrentIndex(p.window.window_size.findData(150))
    assert text_size(p.bar.buttons["check"]) == before


def test_mouse_wheel_changes_no_setting(program):
    """Scrolling the page must not change what happens to be under the mouse."""
    p = program()
    window = p.window
    window.show()
    window.open_page("Settings")
    page = window.pages.currentWidget()
    fields = [*page.findChildren(QSpinBox), *page.findChildren(QComboBox)]
    before = replace(p.settings)
    assert len(fields) >= 9
    for field in fields:
        field.setFocus()
        spot = QPointF(5, 5)
        QApplication.sendEvent(field, QWheelEvent(
            spot, field.mapToGlobal(spot), QPoint(), QPoint(0, -120), Qt.NoButton, Qt.NoModifier,
            Qt.ScrollPhase.NoScrollPhase, False))  # fmt: skip
    assert p.settings == before


@pytest.mark.parametrize("size", PRICES_SIZES)
def test_price_list_shows_names_at_every_size(program, size):
    """Its default place between the panels of the game cannot grow."""
    p = program()
    p.store.data.items[0].item = replace(p.store.data.items[0].item, name="Ventor's Gamble Gold Ring")
    p.settings.prices_size = size
    p.prices.set_size(size)
    p.prices.open_at(PRICES_AREA)
    QApplication.processEvents()
    panel = p.prices.panel
    assert panel.table.columnWidth(2) >= panel.table.sizeHintForColumn(2)
    assert panel.table.horizontalScrollBar().maximum() == 0
    for part in (panel.tab_filter, panel.status_filter, panel.not_sold):
        assert part.width() >= part.minimumSizeHint().width() and part.geometry().right() < panel.width()
    panel.table.selectRow(0)
    hidden = panel.table.isColumnHidden(1)
    assert hidden == (size > 100) and ("row 1, column 1" in panel.stats.text()) == hidden


def test_small_pictures_are_sharp_at_every_size():
    for name in ("down", "up", "tick"):
        assert QPixmap(f"{ASSETS}/{name}.png").width() >= 20 * max(SIZES) / 100


def test_settings_need_no_scrolling_at_the_normal_size(program, monkeypatch):
    monkeypatch.setattr(QScreen, "availableSize", lambda _: QSize(2560, 1392))
    window = program().window
    window.show()
    window.open_page("Settings")
    QApplication.processEvents()
    area = window.pages.currentWidget().findChild(QScrollArea)
    assert area.verticalScrollBar().maximum() == 0


def test_logo_grows_too(program):
    window = program().window
    small = window.logo.pixmap().width()
    window.window_size.setCurrentIndex(window.window_size.findData(150))
    assert window.logo.pixmap().width() == round(small * 1.5)
