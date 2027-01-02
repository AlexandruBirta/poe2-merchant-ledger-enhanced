"""Recording one tab: which items are still red, and what a Ctrl+C turns green."""

from dataclasses import dataclass
from datetime import datetime

from ledger.items import Item, canonical, same_item
from ledger.ocr import ReadError
from ledger.store import Store, StoredItem, Tab
from ledger.tabs import SAME_ICON, GridItem, TabReading, icon_difference, only_light_differs

SIZES = {
    "Rings": (1, 1), "Amulets": (1, 1), "Jewels": (1, 1), "Belts": (2, 1), "Helmets": (2, 2),
    "Gloves": (2, 2), "Boots": (2, 2), "Body Armours": (2, 3),
}  # fmt: skip


@dataclass(frozen=True)
class SoldSlot:
    place: GridItem
    text: str


@dataclass(frozen=True)
class Outcome:
    message: str
    red: tuple[GridItem, ...] = ()
    green: tuple[GridItem, ...] = ()
    sold: tuple[SoldSlot, ...] = ()
    complete: bool = False
    tab_id: int | None = None


class Recorder:
    def __init__(self, store: Store):
        self.store = store
        self.active = False
        self.only_prices = False  # the tab is done, a copy may only bring a new price
        self._tab: Tab | None = None
        self._pressed_at: datetime | None = None
        self._sold: tuple[SoldSlot, ...] = ()
        self._unconfirmed: tuple[int, str] | None = None

    def refuse_other_light(self, reading: TabReading) -> None:
        """Highlight Items or a brightness change must not look like a tab full of other items."""
        old = {(i.col, i.row, i.w, i.h): i.icon for i in self.store.data.items if self._is_here(i, reading.name)}
        pairs = [(old[key], i.icon) for i in reading.items if (key := (i.col, i.row, i.w, i.h)) in old]
        other = sum(icon_difference(a, b) > SAME_ICON and only_light_differs(a, b) for a, b in pairs)
        if other and other >= min(2, len(pairs)):
            raise ReadError("The items look darker or brighter than before. Clear Highlight Items")

    def _is_here(self, stored: StoredItem, tab_name: str) -> bool:
        return stored.tab_name == tab_name and stored.state == "present"

    def press(self, reading: TabReading, now: datetime) -> Outcome:
        """Compare the picture of a tab with what is known. In a round, everything older than it is red."""
        self.refuse_other_light(reading)
        data = self.store.data
        tab = self._find_or_create(reading)
        if data.round and (tab.recorded_at is None or tab.recorded_at < data.round.started_at):
            tab.recorded_at = data.round.started_at
        self._tab, self._pressed_at, self._unconfirmed, self.active = tab, now, None, True
        self.only_prices = False
        gone, nameless = self._compare(tab, reading, now)
        tab.checked_at = now
        self._sold = self._marks(tab, gone if data.round else None)
        notes = []
        if gone:
            notes.append(f"{_count(len(gone))} gone, assumed sold")
        if nameless:
            notes.append(f"{_count(nameless)} without details also gone")
        return self._outcome(notes)

    def refuse_copy(self, cell: tuple[int, int] | None, steady: bool) -> Outcome | None:
        """Why a copy made now cannot count, whatever its text is."""
        if not self.active or self._tab is None:
            return Outcome("Copy not used. To record, press the key again")
        if self._at(cell) is None:
            return self._outcome(["hold the mouse over an item of this tab"])
        if not steady:
            return self._outcome(["Hold the mouse still and press Ctrl+C again"])
        return None

    def copy(self, item: Item, cell: tuple[int, int] | None, steady: bool) -> Outcome:
        refused = self.refuse_copy(cell, steady)
        if refused:
            return refused
        stored = self._at(cell)
        if self.only_prices:
            return self._outcome([self._new_price(item, stored)])
        if SIZES.get(item.item_class, (stored.w, stored.h)) != (stored.w, stored.h):
            return self._outcome(["the copied text is from another item. Press Ctrl+C again"])
        if self._is_twin(item, stored) and self._unconfirmed != (stored.id, item.raw):
            self._unconfirmed = (stored.id, item.raw)
            return self._outcome(["same text as another item. If there are two, press Ctrl+C again"])
        self._unconfirmed = None
        self._record(item, stored)
        return self._outcome([])

    def _new_price(self, item: Item, stored: StoredItem) -> str:
        """Nothing else may change: the stash opens at the same place, and its items have no price."""
        if stored.item is None or not same_item(stored.item, item):
            return "another item. Record this tab again"
        if "\nNote: " not in item.raw:
            return "no price in the copied text"
        if item.price == stored.item.price:
            return "price unchanged"
        stored.item, stored.recorded_at = item, self._pressed_at
        return f"new price {price_text(item)}"

    def pause(self) -> Outcome:
        self.active = self.only_prices = False
        return Outcome("Paused. When the tab is open, press the key again")

    def _find_or_create(self, reading: TabReading) -> Tab:
        for tab in self.store.data.tabs:
            if tab.name == reading.name:
                tab.skipped = False
                return tab
        tab = Tab(self.store.next_id(), reading.name, reading.group, None, False, False)
        self.store.data.tabs.append(tab)
        return tab

    def _present(self) -> list[StoredItem]:
        return [i for i in self.store.data.items if i.tab_id == self._tab.id and i.state == "present"]

    def _at(self, cell: tuple[int, int] | None) -> StoredItem | None:
        if cell is None:
            return None
        col, row = cell
        return next((i for i in self._present() if 0 <= col - i.col < i.w and 0 <= row - i.row < i.h), None)

    def _correct_sales(self, reading: TabReading, now: datetime) -> None:
        """Of two items with one name and price, the list cannot tell which was sold. The tab shows which one left."""
        seen = {(i.col, i.row, i.w, i.h): i.icon for i in reading.items}

        def is_seen(stored: StoredItem) -> bool:
            icon = seen.get((stored.col, stored.row, stored.w, stored.h))
            return icon is not None and icon_difference(stored.icon, icon) <= SAME_ICON

        taken = {(i.col, i.row) for i in self._present()}
        items = {i.id: i for i in self.store.data.items if i.tab_id == self._tab.id and i.item}
        for sale in self.store.data.sales:
            paired = items.get(sale.item_id)
            if paired is None or paired.state != "sold" or paired.gone_at:
                continue
            if sale.confirmed or (paired.col, paired.row) in taken or not is_seen(paired):
                paired.gone_at = now
                continue
            offer = canonical(paired.item.name), paired.item.price
            for other in self._present():
                same = other.item and (canonical(other.item.name), other.item.price) == offer
                if same and other.recorded_at <= sale.first_seen and not is_seen(other):
                    paired.state, other.state, other.gone_at, sale.item_id = "present", "sold", now, other.id
                    break

    def _compare(self, tab: Tab, reading: TabReading, now: datetime) -> tuple[list[StoredItem], int]:
        self._correct_sales(reading, now)
        known = {(i.col, i.row, i.w, i.h): i for i in self._present()}
        gone, nameless = [], 0
        for seen in reading.items:
            stored = known.get((seen.col, seen.row, seen.w, seen.h))
            if stored and icon_difference(stored.icon, seen.icon) <= SAME_ICON:
                stored.last_seen = now
                del known[seen.col, seen.row, seen.w, seen.h]
        for stored in known.values():
            if stored.item is None:
                self.store.data.items.remove(stored)
                nameless += 1
            elif self._leave(stored, now):
                gone.append(stored)
        places = {(i.col, i.row) for i in self._present()}
        for seen in reading.items:
            if (seen.col, seen.row) not in places:
                self._add(tab, seen, None, now)
        return gone, nameless

    def remove_tab(self, tab: Tab) -> None:
        """Its items may have sold before the tab was removed, so they stay candidates until the next full check."""
        for stored in [i for i in self.store.data.items if i.tab_id == tab.id and i.state == "present"]:
            if stored.item is None:
                self.store.data.items.remove(stored)
            else:
                self._leave(stored, stored.last_seen)

    def _leave(self, stored: StoredItem, now: datetime) -> bool:
        """The item is no longer here: assumed sold, unless it was already recorded in its new place."""
        for other in self.store.data.items:
            if other is not stored and other.state == "present" and other.new_here and _moved(stored, other):
                if other.listed_at and other.listed_at > stored.last_seen:  # if both were seen, neither moved
                    other.new_here, other.listed_at = False, stored.listed_at
                    self.store.data.items.remove(stored)
                    return False
        stored.state, stored.gone_at = "gone", now
        return True

    def _add(self, tab: Tab, place: GridItem | StoredItem, item: Item | None, now: datetime) -> StoredItem:
        entry = StoredItem(
            id=self.store.next_id(),
            tab_id=tab.id,
            tab_name=tab.name,
            group=tab.group,
            col=place.col,
            row=place.row,
            w=place.w,
            h=place.h,
            icon=place.icon,
            item=item,
            recorded_at=now if item else None,
            last_seen=now,
            gone_at=None,
            state="present",
        )
        self.store.data.items.append(entry)
        return entry

    def _record(self, item: Item, stored: StoredItem) -> None:
        now = self._pressed_at
        if stored.item and same_item(stored.item, item):
            stored.item, stored.recorded_at = item, now
            return
        if stored.item and stored.recorded_at < now:
            # Same picture, other item: the old one left without the picture showing it.
            old = stored
            old.last_seen = old.recorded_at
            stored = self._add(self._tab, old, None, now)
            self._leave(old, now)
        stored.item, stored.recorded_at, stored.listed_at, stored.new_here = item, now, now, True
        for other in self.store.data.items:
            if other.state == "gone" and _moved(other, stored):
                self.store.data.items.remove(other)
                stored.new_here, stored.listed_at = False, other.listed_at
                break

    def _is_green(self, stored: StoredItem) -> bool:
        """Only a running recording asks for every item again.

        After a cancelled one, an item it found in another slot is asked for too: it may have moved there, and
        something that looks the same may be in its old slot.
        """
        since = self._tab.recorded_at
        if stored.item is None or since is None or stored.recorded_at >= since:
            return stored.item is not None
        newer = (i for i in self._present() if i.item and i.recorded_at >= since)
        return self.store.data.round is None and all(i.item.raw != stored.item.raw for i in newer)

    def _is_twin(self, item: Item, stored: StoredItem) -> bool:
        if stored.item and stored.item.raw == item.raw and self._is_green(stored):
            return False
        return any(o is not stored and self._is_green(o) and o.item.raw == item.raw for o in self._present())

    def _marks(self, tab: Tab, only: list[StoredItem] | None) -> tuple[SoldSlot, ...]:
        """Empty places with what was there: in a round what just left, otherwise all since the last recording."""
        taken = {(i.col + x, i.row + y) for i in self._present() for x in range(i.w) for y in range(i.h)}
        marks: dict[tuple[int, int], SoldSlot] = {}
        for left in self.store.data.items:
            if left.tab_id != tab.id or left.state not in ("gone", "sold") or left.item is None:
                continue
            since = tab.recorded_at
            if left not in only if only is not None else since is not None and left.last_seen < since:
                continue
            cells = {(left.col + x, left.row + y) for x in range(left.w) for y in range(left.h)}
            if not cells & taken:
                place = GridItem(left.col, left.row, left.w, left.h, left.icon)
                marks[left.col, left.row] = SoldSlot(place, price_text(left.item))
        return tuple(marks.values())

    def _outcome(self, notes: list[str]) -> Outcome:
        tab, items = self._tab, self._present()
        green = [i for i in items if self._is_green(i)]
        red = [i for i in items if not self._is_green(i)]
        tab.complete = not red
        self.store.save()
        progress = f"complete: {_count(len(items))}" if tab.complete else f"{len(green)} of {len(items)}"
        if notes:
            message = f"{tab.name}: {', '.join(notes)} ({len(green)}/{len(items)})"
        else:
            message = f"{tab.name} {progress}" if tab.complete else f"{tab.name}: {progress}"
        return Outcome(message, _places(red), _places(green), self._sold, tab.complete, tab.id)


def price_text(item: Item) -> str:
    """Short price for a slot, for example 10 chaos."""
    if item.price is None:
        return "no price"
    return f"{item.price.amount} {item.price.currency.split()[0].lower()}"


def _moved(old: StoredItem, new: StoredItem) -> bool:
    """Equal stats: it is the same item. Items without stats are often equal by chance.

    Between solo and guild tabs a wrong guess would matter most, so both stay candidates there.
    """
    alike = bool(old.item and new.item and old.item.stats) and same_item(old.item, new.item)
    return alike and old.group == new.group


def _places(items: list[StoredItem]) -> tuple[GridItem, ...]:
    return tuple(GridItem(i.col, i.row, i.w, i.h, i.icon) for i in sorted(items, key=lambda i: (i.row, i.col)))


def _count(number: int) -> str:
    return f"{number} item" if number == 1 else f"{number} items"
