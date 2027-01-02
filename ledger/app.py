"""The controller: turns key presses, clicks and Ctrl+C into readings, records and labels.

Only a key press reads the screen, once. Only Ctrl+C while recording reads the clipboard, once.
"""

import logging
import traceback
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta

from PIL import Image
from PySide6.QtCore import QObject, QTimer, Signal

from ledger import ocr, screens, tabs
from ledger.flow import NEW_PRICE, Flow, View
from ledger.history import Row, read_history, read_popup, scroll_handles, was_scrolled
from ledger.intake import Intake
from ledger.items import ItemTextError, parse_item
from ledger.layout import (
    GRID_AREA,
    HISTORY_AREA,
    CalibrationError,
    Layout,
    Rect,
    calibrate,
    covers,
    expected_layout,
    from_window,
    prices_rect,
    still_fits,
    to_reference,
)
from ledger.matching import apply, finish_check, match_popup, match_sales
from ledger.ocr import PanelNotOpen, ReadError
from ledger.overlay import Label
from ledger.settings import Settings, monitor_key
from ledger.store import Store
from ledger.win import GameWindow

log = logging.getLogger("ledger")

READ = {"record_tab": "current", "record_all": "all", "check": None}
REPEATED = timedelta(milliseconds=150)  # several notices of one Ctrl+C
SAME_COPY = timedelta(milliseconds=300)
HELD = timedelta(milliseconds=1100)  # Windows repeats a held key for the first time after 1 second at most
STEADY = timedelta(milliseconds=100)
PRICES_FOR = timedelta(minutes=2)  # after a check or the last copy, a copy may bring a new price
LONGEST_TEXT = 20_000  # no item has more letters
MOUSE_MS, GAME_MS = 20, 250
STRIP = Rect(57, 172, 737, 41)
ARROWS = (Rect(20, 172, 37, 41), Rect(794, 172, 82, 41))
ROW = Rect(903, -15, 620, 93)  # one sale, seen from its name line
WHOLE = Rect(0, 0, 2560, 1440)


@dataclass
class Health:
    game_found: bool = False  # at any time since the start
    key_problems: dict[str, str] = field(default_factory=dict)
    ocr_ok: bool = True
    calibration_problem: str | None = None
    last_key: str = ""
    last_copy: str = ""
    copy_ok: bool = True
    problem: str | None = None  # the last unexpected error, until a key works again


class Controller(QObject):
    front_changed = Signal(bool)  # hotkeys exist only while the game is in front
    data_changed = Signal()
    settings_changed = Signal()

    def __init__(
        self,
        store: Store,
        flow: Flow,
        intake: Intake,
        settings: Settings,
        overlay,
        bar,
        prices,
        capture: Callable,
        mouse: Callable[[GameWindow], tuple[int, int]],
        find_game: Callable[[], GameWindow | None],
        screens: Callable[[], tuple[list[tuple[Rect, float]], Rect]],
        clock: Callable[[], datetime],
    ):
        super().__init__()
        self.store, self.flow, self.intake, self.settings = store, flow, intake, settings
        self.overlay, self.bar, self.prices = overlay, bar, prices
        self._capture, self._mouse, self._find_game = capture, mouse, find_game
        self._screens, self._clock = screens, clock
        self.health = Health(ocr_ok=ocr.available())
        self.failed_picture: Image.Image | None = None  # for the calibration page, never saved
        self._on = True
        self._game: GameWindow | None = None
        self._last_game: GameWindow | None = None
        self._layout: Layout | None = None
        self._rows: list[tuple[Row, int | None]] = []
        self._handles: list[tuple[int, int]] = []  # the scrollbar when the rows were read
        self._progress = (0, 0, 0)
        self._bars_hidden = False
        self._other_tabs: tuple[list[Rect], list[Rect]] = [], []  # in the strip and in the list beside the grid
        self._last_notice: datetime | None = None
        self._last_copy: tuple[str, datetime] | None = None
        self._last_read: tuple[object, datetime] | None = None  # the item under the mouse and when
        self._under_mouse, self._since = None, clock()
        self._prices_until = clock()
        self._reminded: datetime | None = None  # the last check that was too long ago
        prices.moved.connect(self._prices_moved)
        self.mouse_timer = QTimer(self, interval=MOUSE_MS)
        self.mouse_timer.timeout.connect(self.mouse_tick)
        self._say_how_to_go_on()

    # What the user does

    def key(self, action: str) -> None:
        try:
            if action == "prices":
                self._toggle_prices()
            elif action == "overlay":
                self._toggle_overlay()
            else:
                self._read(action)
                self.health.problem = None
        except Exception as error:
            self.failed(error)

    def click(self, action: str) -> None:
        """A click never reads the screen: only a key press is a clear wish for one reading."""
        if action not in READ:
            self.key(action)
        elif READ[action] and self.flow.mode == READ[action]:
            try:
                self.stop()
            except Exception as error:
                self.failed(error)
        else:
            self._say(f"Press {self.settings.keys[action]} in the game")

    def stop(self) -> None:
        self.overlay.clear()
        self._rows = []
        self._show(self.flow.stop(), draw=False)
        self.data_changed.emit()

    def skip(self, name: str) -> None:
        """This tab does not exist any more."""
        self._forget_picture()
        self._show(self.flow.skip(name), draw=False)
        if self.flow.mode:
            self._say_how_to_go_on()

    def new_league(self) -> None:
        """Put all data aside and start empty."""
        self._forget_picture()
        self.store.archive(self._clock())
        self.intake = Intake(self.store)
        self._progress = (0, 0, 0)
        self._say("New league started")
        self.prices.refresh()
        self.data_changed.emit()

    def clipboard_changed(self, read_text: Callable[[], str]) -> None:
        """Windows often reports one Ctrl+C several times, but it may be read only once."""
        if not self._on or self._prices_ended() or not self.flow.recorder.active or self._find_game() is None:
            return
        try:
            if self._last_notice is None or not timedelta(0) <= self._clock() - self._last_notice < REPEATED:
                self._copied(read_text)
        except Exception as error:
            self.failed(error)
        finally:
            self._last_notice = self._clock()

    def mouse_tick(self) -> None:
        """Only the mouse position is looked at: is it still on one item, or on its way to another tab?"""
        if self._game is None or self._layout is None or not self._on:
            return
        if self._prices_ended():
            return
        x, y = from_window(self._layout, *self._mouse(self._game))
        in_strip, in_list = self._other_tabs
        scrolls = any(_inside(place, x, y) for place in (*ARROWS, *in_list))
        if scrolls:
            self._bars_hidden = True
            self.overlay.hide_bars()
        if (scrolls or any(_inside(place, x, y) for place in in_strip)) and self.flow.recorder.active:
            self._show(self.flow.leave_grid())
        place = self._item_at(x, y)
        if place != self._under_mouse:
            self._under_mouse, self._since = place, self._clock()

    # The game window

    def game_tick(self) -> None:
        game = self._find_game()
        self.health.game_found |= game is not None
        if game == self._game:
            return
        before, self._game = self._game, game
        if game is None:
            self._leave_game(before)
        else:
            self._enter_game(game, came_back=before is None)

    def _enter_game(self, game: GameWindow, came_back: bool) -> None:
        last, self._last_game = self._last_game, game
        if last and (last.width, last.height) != (game.width, game.height):
            self._forget_picture()
            self._layout = None
        if came_back:
            self._check_monitors()
            self.prices.set_away(False)
            self.front_changed.emit(True)
        if self._on:
            self._place_bar()
            if self.overlay.view or self.overlay.labels:
                screens.set_rect(self.overlay, _rect(game))
                self.overlay.show()
            if came_back:
                self._remind()

    def _remind(self) -> None:
        """The game's list is not endless, so sales that are never checked get lost. Said once for each check."""
        last, hours = self.store.data.sales_checked_at, self.settings.remind_hours
        if not last or not hours or self.flow.mode or self._reminded == last:
            return
        passed = int((self._clock() - last) / timedelta(hours=1))
        if passed >= hours:
            self._reminded = last
            ago = "1 hour" if passed == 1 else f"{passed} hours"
            self._say(f"Sales last checked {ago} ago. Open Sales History, press {self.settings.keys['check']}")

    def _leave_game(self, before: GameWindow) -> None:
        self.overlay.hide()
        self.bar.hide()
        if self.prices.is_open and covers(self.prices.rect_on_screen(), _rect(before), WHOLE):
            self.prices.set_away(True)
        self.front_changed.emit(False)

    def _check_monitors(self) -> None:
        known = self.settings.monitors
        if self.settings.use_monitors(monitor_key(*self._screens())):
            if self.prices.is_open:
                self.prices.open_at(self._default_prices())
            self._place_bar()
        if self.settings.monitors != known:
            self.settings_changed.emit()

    def reset_places(self) -> None:
        self.settings.reset_places()
        if self.prices.is_open:
            self.prices.open_at(self._default_prices())
        self._place_bar()
        self.settings_changed.emit()

    def _place_bar(self) -> None:
        if self._game and self._on:
            self.bar.place(self._game, self._layout or expected_layout(self._game.width, self._game.height))
            self.bar.wake()

    def _forget_picture(self) -> None:
        """What is drawn belongs to another window size or to an overlay that was switched off."""
        self.flow.recorder.pause()
        self.overlay.clear()
        self._rows = []

    # Price list and overlay

    def _toggle_prices(self) -> None:
        if self.prices.is_open and not self.prices.isHidden():
            self.prices.close_list()
            return
        self._check_monitors()
        self.prices.refresh()
        place = self.settings.prices_place
        on_screen = place and any(_inside(screen, place.x, place.y) for screen, _ in self._screens()[0])
        self.prices.open_at(place if on_screen else self._default_prices())

    def _default_prices(self) -> Rect:
        game = self._find_game()
        return prices_rect(_rect(game) if game else None, self._screens()[1])

    def _prices_moved(self, rect: Rect) -> None:
        self.settings.prices_place = rect
        self.settings_changed.emit()

    def _toggle_overlay(self) -> None:
        self._on = not self._on
        if self._on:
            self._place_bar()
            self._say_how_to_go_on()
        else:
            self._forget_picture()
            self.bar.hide()
            self.prices.close_list()

    def _say_how_to_go_on(self) -> None:
        action = next((a for a, mode in READ.items() if mode and mode == self.flow.mode), None)
        self._say(f"Press {self.settings.keys[action]} to go on recording" if action else "")

    # Reading the screen

    def _read(self, action: str) -> None:
        self.game_tick()
        game = self._game
        if game is None:
            return
        self._on = True
        ended = self.flow.make_way(READ[action])
        if ended:
            self._show(ended)
        position = self._mouse(game)
        picture = self._capture(game, (self.overlay, self.bar, self.prices))
        problem = self._find_layout(picture)
        layout = self._layout or expected_layout(picture.width, picture.height)
        self._place_bar()
        reference, mouse = to_reference(picture, layout), from_window(layout, *position)
        if self._read_popup(game, layout, reference, mouse):
            self._note_key(action, "sale under the mouse compared")
            return
        history = self._read_sales(game, layout, reference, mouse)
        try:
            merchant = self._read_merchant(action, game, layout, reference, mouse, problem)
            refused = None if merchant else "Open a merchant tab first"
        except ReadError as error:
            merchant = refused = str(error)
        if refused:  # the stash opens at the same place, so no copy may count until a tab was read again
            self._show(self.flow.leave_grid())
        self._close_covering_prices(game, history is not None, merchant is not None)
        if merchant is None and (history is None or READ[action]):
            merchant = "Open a merchant tab first" if READ[action] else "Open a merchant tab or Sales History"
        self._say(". ".join(text for text in (history, merchant) if text))
        done, total, _ = self._progress
        result = f"tab not read: {refused}" if refused else f"{done} of {total} items recorded"
        self._note_key(action, f"sales list {'read' if self._rows else 'not read'}, {result}")
        self.data_changed.emit()

    def _find_layout(self, picture: Image.Image) -> CalibrationError | None:
        """Measure the grid if that was not done for this window yet."""
        known = self._layout
        if known and (known.width, known.height) == picture.size and still_fits(picture, known):
            return None
        self._layout = None
        self.flow.recorder.pause()  # without the grid no copy can be given to a slot
        try:
            self._layout = calibrate(picture)
        except CalibrationError as error:
            if error.step != "merchant":
                self.health.calibration_problem, self.failed_picture = str(error), picture
            return error
        self.health.calibration_problem = self.failed_picture = None
        return None

    def calibrate_by_hand(self, corners: tuple[int, int, int, int]) -> None:
        """Two opposite corners of the slots, marked on the last failed picture. Raises CalibrationError."""
        self._layout = calibrate(self.failed_picture, corners)
        self.health.calibration_problem = self.failed_picture = None

    def calibrate_again(self) -> None:
        self._forget_picture()
        self._layout = None

    def _read_popup(self, game: GameWindow, layout: Layout, reference: Image.Image, mouse: tuple[int, int]) -> bool:
        """The hover popup shows the stats of one sale, which settles it."""
        if not self.overlay.labels:
            self._rows = []  # without labels on the screen the list may have been scrolled
        x, y = mouse
        hit = next(((r, s) for r, s in self._rows if _inside(replace(ROW, y=r.y + ROW.y), x, y)), None)
        sale = next((s for s in self.store.data.sales if hit and s.id == hit[1]), None)
        popup = read_popup(reference, hit[0].name, hit[0].maybe_cut, hit[0].y) if sale else None
        if popup is None:
            return False
        if was_scrolled(self._handles, reference):
            self._say(f"The list was scrolled. Press {self.settings.keys['check']} with the mouse off the list first")
            return True
        data = self.store.data
        result = match_popup(sale, popup, data.items, data.sales)
        apply(self.store, {sale.id: result})
        apply(self.store, match_sales(data.sales, data.items))
        self._show_labels(game, layout)
        self._say(f"{sale.label}: {sale.reason}")
        self.data_changed.emit()
        return True

    def _read_sales(self, game: GameWindow, layout: Layout, reference, mouse: tuple[int, int]) -> str | None:
        """The message about Sales History, or None if it is not open."""
        known, self._rows = bool(self._rows), []
        try:
            page = read_history(reference)
        except PanelNotOpen:
            return None
        except ReadError as error:
            if not known and _inside(HISTORY_AREA, *mouse):
                return f"Press {self.settings.keys['check']} once with the mouse off the list"
            return str(error)
        data = self.store.data
        result = self.intake.add(page, self._clock())
        apply(self.store, match_sales(data.sales, data.items))
        if result.status in ("reached", "end") and self.intake.started_at:
            data.sales_checked_at = self.intake.started_at  # newer sales are above, and were not read
            finish_check(self.store, self.intake.started_at, result.status == "reached")
        self._rows = list(zip(page.rows, result.sale_ids, strict=True))
        self._handles = scroll_handles(reference)
        self._show_labels(game, layout)
        return result.message

    def _show_labels(self, game: GameWindow, layout: Layout) -> None:
        sales = {s.id: s for s in self.store.data.sales}
        known = [(row, sales[number]) for row, number in self._rows if number is not None]
        labels = [Label(row, s.label, s.group or s.label, s.confirmed) for row, s in known]
        self.overlay.show_labels(game, layout, labels)

    def _read_merchant(self, action, game, layout, reference, mouse, problem: CalibrationError | None) -> str | None:
        """The message about the merchant tab, or None if it is not open. Raises ReadError."""
        if problem:
            if problem.step == "merchant":
                return None
            raise ReadError(str(problem))
        try:
            reading = tabs.read_tab(reference, layout.empty_slot)
        except PanelNotOpen:
            return None
        if _item_in(reading.items, tabs.cell_at(*mouse)):  # its popup is there or about to open
            raise ReadError(tabs.COVERED)
        self._other_tabs = _other_tabs(reference, reading)
        now, mode = self._clock(), READ[action]
        self._bars_hidden = False
        view = self.flow.record(mode, reading, now) if mode else self.flow.check(reading, now)
        self._show(view)
        return view.message

    def _close_covering_prices(self, game: GameWindow, history: bool, merchant: bool) -> None:
        self.prices.refresh()
        if self.prices.is_open:
            place, areas = self.prices.rect_on_screen(), [(history, HISTORY_AREA), (merchant, GRID_AREA)]
            if any(is_open and covers(place, _rect(game), area) for is_open, area in areas):
                self.prices.close_list()

    # Copies

    def _copied(self, read_text: Callable[[], str]) -> None:
        now, (x, y) = self._clock(), from_window(self._layout, *self._mouse(self._game))
        cell, place = tabs.cell_at(x, y), self._item_at(x, y)
        if self.flow.recorder.only_prices and cell is None:
            return  # nobody asked for this copy, so it is no fault
        if self._last_read and self._last_read[0] == place and timedelta(0) <= now - self._last_read[1] < HELD:
            return  # the key is still held
        steady = place == self._under_mouse and now - self._since >= STEADY
        refused = self.flow.refuse_copy(cell, steady)
        if refused:
            self._note_copy("not read, the bar says why")
            self._show(refused)
            return
        try:
            text = read_text()
        except OSError:
            self._note_copy("not recorded: the clipboard was locked")
            self._say("Press Ctrl+C again")
            return
        self._last_read = place, now
        # Windows often reports one Ctrl+C several times. The next notice waits until this one is handled.
        repeated = self._last_copy and self._last_copy[0] == text and self._clock() - self._last_copy[1] < SAME_COPY
        try:
            if not repeated:
                self._use_copy(text, cell)
        finally:
            self._last_copy = text, self._clock()

    def _use_copy(self, text: str, cell: tuple[int, int] | None) -> None:
        only_prices = self.flow.recorder.only_prices
        if only_prices and "Item Class:" not in text:
            return  # nobody asked for this copy, so it is no fault
        if "Item Class:" not in text or len(text) > LONGEST_TEXT:
            self._note_copy("not recorded: the copied text was not an item")
            return
        try:
            item = parse_item(text)
        except ItemTextError as error:
            self._note_copy(f"not recorded: {error}")
            self._say(str(error))
            return
        self._show(self.flow.copy(item, cell, steady=True))
        if only_prices:
            self._note_copy("compared for a new price")
        else:
            recorded = any(stored.item is item for stored in self.store.data.items)
            self._note_copy("recorded" if recorded else "not recorded, the bar says why")
        self.prices.refresh()
        self.data_changed.emit()

    def _item_at(self, x: int, y: int) -> object:
        """The item under the mouse. Moving inside one item does not count as moving."""
        cell, view = tabs.cell_at(x, y), self.overlay.view
        if view is None:
            return cell
        found = _item_in((*view.red, *view.green), cell)
        return (found.col, found.row) if found else cell

    # What the user sees

    def _show(self, view: View, draw: bool = True) -> None:
        if self._bars_hidden:
            view = replace(view, bars=())
        if draw and self._game:  # also without a layout, so that old frames go away
            layout = self._layout or expected_layout(self._game.width, self._game.height)
            self.overlay.show_view(self._game, layout, view)
        self._progress = len(view.green), len(view.green) + len(view.red), len(view.left)
        self._say(view.message)
        if self.flow.recorder.only_prices:
            self._prices_until = self._clock() + PRICES_FOR
        if view.running or self.flow.recorder.active:
            self.mouse_timer.start()
        else:
            self.mouse_timer.stop()

    def _prices_ended(self) -> bool:
        """Is the time for new prices over? The bar may be hidden and stays so."""
        over = self.flow.recorder.only_prices and self._clock() > self._prices_until
        if over:
            self._end_prices()
            self.bar.set_progress(self.bar.text.removesuffix(NEW_PRICE), *self._progress, self.flow.mode)
        return over

    def _end_prices(self) -> None:
        self.flow.recorder.pause()
        self.mouse_timer.stop()

    def _say(self, text: str) -> None:
        self.bar.set_progress(text, *self._progress, self.flow.mode)
        if self._on and self._game:
            self.bar.wake()

    def _note_key(self, action: str, result: str) -> None:
        self.health.last_key = f"{self._clock():%H:%M:%S} {self.settings.keys[action]}: {result}"
        log.info("key %s", self.health.last_key)

    def _note_copy(self, result: str) -> None:
        self.health.copy_ok = not result.startswith("not ")
        self.health.last_copy = f"{self._clock():%H:%M:%S} {result}"
        log.info("copy %s", self.health.last_copy)

    def set_key_problem(self, action: str, problem: str) -> None:
        self.health.key_problems[action] = problem
        self.bar.set_key_problem(action, problem)

    def failed(self, error: Exception) -> None:
        """The error's own text may contain item names, so only its type and place are logged."""
        steps = (f"{step.filename}:{step.lineno}" for step in traceback.extract_tb(error.__traceback__))
        log.error("%s at %s", type(error).__name__, " > ".join(steps))
        self.health.problem = f"{self._clock():%H:%M:%S} {type(error).__name__}"
        self._say("Something failed. See Help in the app window")


def _item_in(items: Iterable[tabs.GridItem], cell: tuple[int, int] | None) -> tabs.GridItem | None:
    if cell is None:
        return None
    return next((i for i in items if 0 <= cell[0] - i.col < i.w and 0 <= cell[1] - i.row < i.h), None)


def _other_tabs(reference: Image.Image, reading: tabs.TabReading) -> tuple[list[Rect], list[Rect]]:
    """Where a click opens another tab: in the strip, and in the list beside the grid if that is open.

    The open tab is left out: after clicking it the mouse is often still there when the key is pressed.
    """
    opened = next(t for t in reading.strip if t.selected)
    end = STRIP.x + STRIP.w
    strip = [
        Rect(STRIP.x, STRIP.y, opened.x - STRIP.x, STRIP.h),
        Rect(opened.right, STRIP.y, end - opened.right, STRIP.h),
    ]
    rows, row = tabs.read_tab_list(reference)
    x, width, height = tabs.LIST_X, tabs.LIST_RIGHT - tabs.LIST_X, tabs.LIST_ROW
    beside = [Rect(x, round(tabs.LIST_Y + n * height), width, round(height) + 1) for n in range(rows) if n != row]
    return strip, beside


def _rect(game: GameWindow) -> Rect:
    return Rect(game.x, game.y, game.width, game.height)


def _inside(area: Rect, x: int, y: int) -> bool:
    return area.x <= x < area.x + area.w and area.y <= y < area.y + area.h
