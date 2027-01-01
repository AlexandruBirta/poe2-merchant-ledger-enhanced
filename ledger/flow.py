"""Recording one tab or all tabs, and what is left to do. Everything follows from the data file."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime

from ledger.items import Item
from ledger.recording import Outcome, Recorder, SoldSlot
from ledger.store import Round, Store, Tab
from ledger.tabs import GridItem, StripTab, TabReading

GROUPS = ("Solo", "Guild")
ACTION = {"current": "record_tab", "all": "record_all"}
NEW_PRICE = ". New price? Copy that item again"
STOPPED = "Recording stopped. Everything copied is kept"


@dataclass(frozen=True)
class TabBar:
    x: int
    right: int
    state: str  # todo, current or done


@dataclass(frozen=True)
class View:
    message: str
    red: tuple[GridItem, ...] = ()
    green: tuple[GridItem, ...] = ()
    sold: tuple[SoldSlot, ...] = ()
    bars: tuple[TabBar, ...] = ()
    left: tuple[str, ...] = ()
    running: bool = True


class Flow:
    def __init__(self, recorder: Recorder, store: Store, key_of: Callable[[str], str] = str):
        self.recorder = recorder
        self.store = store
        self._key_of = key_of
        self._strip: tuple[StripTab, ...] = ()
        self._view = View("", running=False)

    @property
    def mode(self) -> str | None:
        return self.store.data.round.mode if self.store.data.round else None

    def record(self, mode: str, reading: TabReading, now: datetime) -> View:
        """Start a full recording, or continue the running one."""
        self.recorder.refuse_other_light(reading)
        if self.mode == "all" and mode == "current":
            if self._is_done(reading.name):
                self._tab(reading.name).recorded_at = now  # everything older is red again
        elif self.store.data.round:
            self.store.data.round.mode = mode
        else:
            self.store.data.round = Round(mode, now)
        self._strip = reading.strip
        return self._show(self.recorder.press(reading, now))

    def check(self, reading: TabReading, now: datetime) -> View:
        """Quick check: only new items are red. A running recording is left alone."""
        if self.mode:
            if not self.recorder.is_on(reading.name):
                self.leave_grid()
            button = {"current": "Record tab", "all": "Record all"}[self.mode]
            key = self._key_of(ACTION[self.mode])
            return replace(self._view, message=f"A recording is running. Press {key}. Click {button} to stop")
        self._strip = reading.strip
        return self._show(self.recorder.press(reading, now))

    def refuse_copy(self, cell: tuple[int, int] | None, steady: bool) -> View | None:
        """Asked before the clipboard is read. A copy that cannot count is not read at all."""
        outcome = self.recorder.refuse_copy(cell, steady)
        return self._copied(outcome) if outcome else None

    def copy(self, item: Item, cell: tuple[int, int] | None, steady: bool) -> View:
        return self._copied(self.recorder.copy(item, cell, steady))

    def _copied(self, outcome: Outcome) -> View:
        if outcome.tab_id is None:
            return replace(self._view, message=outcome.message)
        return self._show(outcome, copied=True)

    def stop(self) -> View:
        self.recorder.pause()
        self.store.data.round = None
        self.store.save()
        self._view = View(STOPPED, running=False)
        return self._view

    def leave_grid(self) -> View:
        """The mouse went to the tab names: another tab may open, so nothing more is recorded here."""
        done, message = self.recorder.only_prices, self.recorder.pause().message
        if done:
            message = self._view.message.removesuffix(NEW_PRICE)
        self._view = replace(self._view, message=message, red=(), green=(), sold=())
        return self._view

    def skip(self, name: str) -> View:
        """This tab does not exist, or no longer."""
        tab = self._tab(name)
        if tab is None:
            tab = Tab(self.store.next_id(), name, name.split()[0].upper(), None, False, True)
            self.store.data.tabs.append(tab)
        tab.skipped = True
        self.recorder.pause()
        self.recorder.remove_tab(tab)
        left = self._left() if self.mode == "all" else ()
        message = ""
        if self.mode == "all" and not left:
            self.store.data.round, message = None, self._all_recorded()
        elif self.mode == "current" and not self._is_open():
            self.store.data.round, message = None, STOPPED
        self.store.save()
        self._view = View(message, left=left, running=self.mode is not None)
        return self._view

    def _show(self, outcome: Outcome, copied: bool = False) -> View:
        message, running, mode = outcome.message, True, self.mode
        left = self._left() if mode == "all" else ()
        bars = tuple(TabBar(t.x, t.right, self._state(t)) for t in self._strip) if mode == "all" else ()
        if mode is None:
            running = bool(outcome.red)
        elif outcome.complete and not left:
            running = False
            if mode == "all":
                message = self._all_recorded()
            self.store.data.round = None
            self.store.save()
        elif outcome.complete:
            message += f". Open a red tab, press {self._key_of('record_all')}"
        if not running and outcome.green:
            self.recorder.only_prices = True
            message += NEW_PRICE if outcome.complete and not copied else ""
        elif not running:
            self.recorder.pause()
        self._view = View(message, outcome.red, outcome.green, outcome.sold, bars, left, running)
        return self._view

    def _state(self, tab: StripTab) -> str:
        if self._is_done(tab.name):
            return "done"
        return "current" if tab.selected else "todo"

    def _is_done(self, name: str) -> bool:
        tab = self._tab(name)
        return bool(tab and tab.complete and tab.recorded_at and tab.recorded_at >= self.store.data.round.started_at)

    def _is_open(self) -> bool:
        """Is a tab of this recording still unfinished?"""
        start = self.store.data.round.started_at
        tabs = (t for t in self.store.data.tabs if t.recorded_at and t.recorded_at >= start)
        return any(not t.complete and not t.skipped for t in tabs)

    def _all_recorded(self) -> str:
        return f"All {sum(not t.skipped for t in self.store.data.tabs)} tabs recorded"

    def _tab(self, name: str) -> Tab | None:
        return next((t for t in self.store.data.tabs if t.name == name), None)

    def _left(self) -> tuple[str, ...]:
        """The names tell which tabs exist."""
        skipped = {t.name for t in self.store.data.tabs if t.skipped}
        names = {t.name for t in self.store.data.tabs} - skipped | {t.name for t in self._strip}
        return tuple(n for n in all_names(names) if n not in skipped and not self._is_done(n))


def all_names(known: set[str]) -> list[str]:
    """From 1 to the highest known number in each group."""
    names = []
    for word in GROUPS:
        highest = max((int(n.split()[1]) for n in known if n.startswith(word)), default=0)
        names += [f"{word} {n}" for n in range(1, highest + 1)]
    return names
