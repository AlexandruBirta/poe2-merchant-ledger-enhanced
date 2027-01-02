"""What the owner was told the app does, played through with a shop that knows the truth.

`Shop` is the game: it has the real items, and it calls the app in the same order as `Controller`.
"""

import itertools
import random
from decimal import Decimal

import pytest
from helpers import at, cell, item, reading
from test_recording import places

from ledger.flow import Flow
from ledger.home import earnings, next_step
from ledger.items import canonical
from ledger.matching import HOVER, apply, finish_check, match_sales
from ledger.payout import open_payout
from ledger.prices import incomplete_tabs, price_list
from ledger.recording import Recorder
from ledger.store import Sale, Store

MODES = {"F7": None, "F8": "current", "F10": "all"}
NAMES = ("Solo 1", "Solo 2", "Guild 1", "Guild 2")
LABELS = {"present": "in tab", "gone": "sold?", "sold": "sold", "not_sold": "not sold"}


def thing(n, price="10 chaos", stat=None):
    """Every number is another item. The letters are safe from OCR's lookalikes."""
    word = "".join("ABCDEFGHJK"[int(digit)] for digit in f"{n:03}")
    return item(f"Gem {word} Ruby", price, stat or f"{n + 1}% increased Life")


class Shop:
    def __init__(self, path, names=NAMES):
        self.path, self.minute = path, 0
        self.tabs = {name: {} for name in names}  # slot -> shade and item
        self.open, self.view, self.sold = names[0], None, []
        self.start()

    def start(self):
        self.store = Store(self.path)
        self.flow = Flow(Recorder(self.store), self.store)

    def put(self, tab, col, thing_, shade=10):
        self.tabs[tab][col] = shade, thing_

    def go(self, tab):
        """To open another tab the mouse crosses the tab names, which pauses the recording."""
        if tab != self.open:
            if self.flow.recorder.active:
                self.view = self.flow.leave_grid()
            self.open = tab

    def key(self, key, tab=None, refused=False):
        if tab:
            self.go(tab)
        self.minute += 1
        ended = self.flow.make_way(MODES[key])
        self.view = ended or self.view
        if refused:
            if self.flow.recorder.active:
                self.view = self.flow.leave_grid()
            return self.view
        slots = self.tabs[self.open]
        picture = reading(self.open, *(cell(c, shade=s) for c, (s, _) in sorted(slots.items())), strip=tuple(self.tabs))
        if MODES[key]:
            self.view = self.flow.record(MODES[key], picture, at(self.minute))
        else:
            self.view = self.flow.check(picture, at(self.minute))
        return self.view

    def copy(self, *cols):
        for col in cols or sorted(self.tabs[self.open]):
            self.view = self.flow.copy(self.tabs[self.open][col][1], (col, 0), True)
        return self.view

    def record(self, *names, key="F8"):
        for name in names or self.tabs:
            self.key(key, name)
            self.copy()

    def sell(self, tab, col):
        self.sold.append((tab, self.tabs[tab].pop(col)[1]))

    def check_sales(self):
        """F7 on Sales History, read to the last known sale."""
        self.minute += 1
        self.view = self.flow.make_way(None) or self.view
        new = []
        for _, sold in self.sold[len(self.store.data.sales) :]:
            new.append(Sale(
                self.store.next_id(), sold.name, False, sold.price, False, False, at(self.minute), "UNKNOWN", None,
                None, "", False, False))  # fmt: skip
            self.store.data.sales.insert(0, new[-1])
        apply(self.store, match_sales(self.store.data.sales, self.store.data.items))
        finish_check(self.store, at(self.minute), True)
        return [s.label for s in new]

    def entries(self, tab=None):
        """What the app knows: name, tab and status."""
        known = [i for i in self.store.data.items if i.item and tab in (None, i.tab_name)]
        return sorted((i.item.name, i.tab_name, LABELS[i.state]) for i in known)

    def listed(self, thing_):
        return [i.listed_at for i in self.store.data.items if i.item and i.item.name == thing_.name]


@pytest.fixture
def shop(tmp_path):
    return Shop(tmp_path / "data.json")


A, B, C, D = (thing(n) for n in range(1, 5))


def red(shop):
    return [col for col, _ in places(shop.view.red)]


def green(shop):
    return [col for col, _ in places(shop.view.green)]


# 1. Adding an item to a recorded tab


@pytest.mark.parametrize("name", NAMES)
def test_new_item_alone_is_red(shop, name):
    shop.put(name, 0, A), shop.put(name, 1, B, 90)
    shop.record(name)
    shop.put(name, 5, C, 200)
    shop.key("F7")
    assert (red(shop), green(shop)) == ([5], [0, 1])
    shop.copy(5)
    assert red(shop) == [] and shop.entries() == [(x.name, name, "in tab") for x in (A, B, C)]


def test_several_new_items_with_one_key(shop):
    shop.put("Solo 1", 0, A)
    shop.record("Solo 1")
    for col, new in enumerate((B, C, D), 1):
        shop.put("Solo 1", col, new, 50 * col)
    shop.key("F7")
    assert red(shop) == [1, 2, 3]
    shop.copy(1, 2, 3)
    assert len(shop.entries()) == 4 and shop.store.data.tabs[0].complete


def test_other_picture_in_the_same_slot_is_new(shop):
    shop.put("Solo 1", 0, A)
    shop.record("Solo 1")
    shop.put("Solo 1", 0, B, 200)
    shop.key("F7")
    assert red(shop) == [0]
    shop.copy(0)
    assert shop.entries() == [(A.name, "Solo 1", "sold?"), (B.name, "Solo 1", "in tab")]


def test_lookalike_in_the_same_slot_needs_f8(shop):
    """F7 cannot see it, and says so by showing green. It must not take its copy for a new price."""
    shop.put("Solo 1", 0, A)
    shop.record("Solo 1")
    shop.put("Solo 1", 0, B)
    shop.key("F7")
    assert red(shop) == []
    shop.copy(0)
    assert "another item" in shop.view.message and shop.entries() == [(A.name, "Solo 1", "in tab")]
    shop.key("F8"), shop.copy(0)
    assert shop.entries() == [(A.name, "Solo 1", "sold?"), (B.name, "Solo 1", "in tab")]


def test_uncopied_item_that_sells_is_unknown(shop):
    shop.put("Solo 1", 0, A)
    shop.key("F7")
    shop.sell("Solo 1", 0)
    assert shop.check_sales() == ["UNKNOWN"]


# 2. Changing a price


@pytest.mark.parametrize("before", [(), ("F8",), ("F10",), ("F8", "F10"), ("F10", "F8")])
def test_new_price_after_f7_whatever_ran_before(shop, before):
    shop.put("Solo 1", 0, A), shop.put("Solo 1", 1, B, 90)
    shop.record("Solo 1")
    for key in before:
        shop.key(key)
    shop.put("Solo 1", 0, thing(1, "7 chaos"))
    shop.key("F7")
    assert red(shop) == []
    shop.copy(0)
    assert "new price 7 chaos" in shop.view.message and len(shop.entries()) == 2
    shop.sell("Solo 1", 0)
    assert shop.check_sales() == ["Solo 1"]


def test_new_price_while_another_item_is_still_red(shop):
    shop.put("Solo 1", 0, A)
    shop.record("Solo 1")
    shop.put("Solo 1", 0, thing(1, "7 chaos")), shop.put("Solo 1", 1, B, 90)
    shop.key("F7")
    shop.copy(0)
    assert red(shop) == [1] and shop.store.data.items[0].item.price.amount == 7 and len(shop.entries()) == 1


def test_sale_at_a_price_that_was_never_copied_is_no_guess(shop):
    shop.put("Solo 1", 0, A)
    shop.record("Solo 1")
    shop.put("Solo 1", 0, thing(1, "7 chaos"))
    shop.sell("Solo 1", 0)
    assert shop.check_sales() == [HOVER]


# 3. F8 resets nothing and makes no duplicates


@pytest.mark.parametrize("keys", list(itertools.product(("F7", "F8", "F10"), repeat=3)), ids="-".join)
def test_recording_again_makes_no_duplicates(shop, keys):
    for col, new in enumerate((A, B, C)):
        shop.put("Solo 1", col, new, 50 * col)
    shop.record("Solo 1")
    before, dates = shop.entries(), [i.listed_at for i in shop.store.data.items]
    for key in keys:
        shop.key(key)
        shop.copy(), shop.copy(1, 1)
    assert shop.entries() == before and [i.listed_at for i in shop.store.data.items] == dates


def test_f8_turns_red_but_forgets_nothing(shop):
    shop.put("Solo 1", 0, A), shop.put("Solo 1", 1, B, 90)
    shop.record("Solo 1")
    shop.key("F8")
    assert red(shop) == [0, 1] and len(shop.entries()) == 2
    shop.sell("Solo 1", 0)
    assert shop.check_sales() == ["Solo 1"]


def test_f8_leaves_other_tabs_and_sales_alone(shop):
    shop.put("Solo 1", 0, A), shop.put("Solo 1", 1, D, 90), shop.put("Guild 1", 0, B)
    shop.record("Solo 1", "Guild 1")
    shop.sell("Solo 1", 1)
    shop.check_sales()
    sales, other = repr(shop.store.data.sales), shop.entries("Guild 1")
    shop.key("F8", "Solo 1"), shop.copy(), shop.key("F8")
    assert repr(shop.store.data.sales) == sales and shop.entries("Guild 1") == other


# 4. Two identical items


def test_identical_items_need_a_second_copy(shop):
    shop.put("Solo 1", 0, A), shop.put("Solo 1", 1, A)
    shop.key("F8")
    shop.copy(0), shop.copy(1)
    assert "same text as another item" in shop.view.message and red(shop) == [1]
    shop.copy(1)
    assert red(shop) == [] and len(shop.entries()) == 2


def test_identical_item_added_later_is_asked_for_too(shop):
    shop.put("Solo 1", 0, A)
    shop.record("Solo 1")
    shop.key("F8")  # left without a copy
    shop.put("Solo 1", 1, A)
    shop.key("F7"), shop.copy(1)
    assert "same text as another item" in shop.view.message and red(shop) == [1]


# 5. Moving an item


@pytest.mark.parametrize("old,new", [("Solo 1", "Solo 2"), ("Guild 2", "Guild 1")])
@pytest.mark.parametrize("old_first", [True, False])
def test_move_inside_a_group_leaves_one_entry(shop, old, new, old_first):
    shop.put(old, 0, A)
    shop.record(old, new)
    listed = shop.listed(A)
    shop.put(new, 3, shop.tabs[old].pop(0)[1])
    for name in (old, new) if old_first else (new, old):
        shop.key("F7", name), shop.copy()
    assert shop.entries() == [(A.name, new, "in tab")] and shop.listed(A) == listed
    shop.sell(new, 3)
    assert shop.check_sales() == [new]


@pytest.mark.parametrize("old,new", [("Solo 1", "Guild 1"), ("Guild 1", "Solo 1")])
def test_move_between_groups_keeps_both_until_the_sales_are_checked(shop, old, new):
    shop.put(old, 0, A)
    shop.record(old, new)
    shop.put(new, 3, shop.tabs[old].pop(0)[1])
    for name in (new, old):
        shop.key("F7", name), shop.copy()
    assert sorted(shop.entries()) == sorted([(A.name, old, "sold?"), (A.name, new, "in tab")])
    shop.check_sales()
    assert sorted(shop.entries()) == sorted([(A.name, old, "not sold"), (A.name, new, "in tab")])
    shop.sell(new, 3)
    assert shop.check_sales() == [new]


def test_moved_item_that_sells_before_the_old_tab_is_checked_is_no_guess(shop):
    shop.put("Solo 1", 0, A)
    shop.record("Solo 1", "Guild 1")
    shop.put("Guild 1", 3, shop.tabs["Solo 1"].pop(0)[1])
    shop.key("F7", "Guild 1"), shop.copy()
    shop.sell("Guild 1", 3)
    assert shop.check_sales() == [HOVER]


# 6. Taking an item out


@pytest.mark.parametrize("key", ["F7", "F8", "F10"])
def test_removed_item_is_assumed_sold_but_earns_nothing(shop, key):
    shop.put("Guild 1", 0, A), shop.put("Guild 1", 1, B, 90)
    shop.record("Guild 1")
    del shop.tabs["Guild 1"][0]
    shop.key(key)
    assert "1 item gone, assumed sold" in shop.view.message and (A.name, "Guild 1", "sold?") in shop.entries()
    assert not any(earnings(shop.store.data).values()) and not open_payout(shop.store.data).total
    shop.check_sales()
    assert (A.name, "Guild 1", "not sold") in shop.entries() and not open_payout(shop.store.data).total


def test_real_sale_earns_its_price(shop):
    shop.put("Guild 1", 0, A)
    shop.record("Guild 1")
    shop.sell("Guild 1", 0)
    shop.key("F7")
    assert shop.check_sales() == ["Guild 1"] and shop.entries() == [(A.name, "Guild 1", "sold")]
    assert open_payout(shop.store.data).total == {"Chaos Orb": Decimal(10)}


def test_removed_item_stays_open_while_a_hover_row_could_be_it(shop):
    shop.put("Solo 1", 0, A), shop.put("Guild 1", 0, A)
    shop.record("Solo 1", "Guild 1")
    shop.sell("Solo 1", 0)
    shop.key("F7", "Solo 1")
    assert shop.check_sales() == [HOVER] and (A.name, "Solo 1", "sold?") in shop.entries()


@pytest.mark.parametrize("tab,col", [("Solo 1", 0), ("Solo 1", 7), ("Solo 2", 2)])
def test_item_put_back_while_it_is_assumed_sold(shop, tab, col):
    shop.put("Solo 1", 0, A)
    shop.record("Solo 1")
    listed = shop.listed(A)
    taken = shop.tabs["Solo 1"].pop(0)
    shop.key("F7")
    shop.tabs[tab][col] = taken
    shop.key("F7", tab)
    assert red(shop) == [col]
    shop.copy()
    assert shop.entries() == [(A.name, tab, "in tab")] and shop.listed(A) == listed


# 7. Keys that interrupt each other


@pytest.mark.parametrize("keys", list(itertools.product(("F7", "F8", "F10"), repeat=4)), ids="-".join)
def test_the_latest_key_decides(shop, keys):
    """All orders of four keys, with a copy between them that is never lost."""
    for col in range(6):
        shop.put("Solo 1", col, thing(col), 20 * col)
    shop.put("Solo 2", 0, D)
    for step, key in enumerate(keys):
        shop.key(key)
        assert shop.flow.mode == MODES[key] and bool(shop.view.bars) == (key == "F10")
        assert bool(shop.view.left) == (key == "F10")
        shop.copy(step)
        assert step in green(shop)
    known = {i.col for i in shop.store.data.items if i.item}
    assert known == set(range(len(keys)))
    shop.key("F7")
    assert green(shop) == sorted(known) and red(shop) == [4, 5]


@pytest.mark.parametrize("running,pressed", [("F8", "F7"), ("F10", "F7"), ("F10", "F8")])
def test_refused_key_still_ends_the_other_recording(shop, running, pressed):
    shop.put("Solo 1", 0, A)
    shop.key(running), shop.key(pressed, refused=True)
    assert shop.flow.mode is None and not shop.flow.recorder.active and not shop.view.red
    assert "press the key again" in shop.flow.refuse_copy((0, 0), True).message
    assert shop.entries() == []


@pytest.mark.parametrize("running,pressed", [("F8", "F8"), ("F10", "F10"), ("F8", "F10")])
def test_refused_key_that_goes_on_loses_nothing(shop, running, pressed):
    """The recording waits for the next key. The latest key still decides which one it is."""
    shop.put("Solo 1", 0, A), shop.put("Solo 1", 1, B, 90)
    shop.key(running), shop.copy(0), shop.key(pressed, refused=True)
    assert shop.flow.mode == MODES[pressed] == Store(shop.path).data.round.mode
    shop.copy(1)
    assert len(shop.entries()) == 1
    shop.key(pressed)
    assert (green(shop), red(shop)) == ([0], [1])


def test_f7_finishes_what_an_interrupted_f10_left(shop):
    for n, name in enumerate(NAMES):
        shop.put(name, 0, thing(n)), shop.put(name, 1, thing(10 + n), 90)
    shop.record("Solo 1", key="F10")
    shop.key("F10", "Solo 2"), shop.copy(0)
    shop.check_sales()
    assert shop.flow.mode is None and incomplete_tabs(shop.store.data) == ["Solo 2"]  # the others were never seen
    for name, expected in (("Solo 1", []), ("Solo 2", [1]), ("Guild 1", [0, 1]), ("Guild 2", [0, 1])):
        shop.key("F7", name)
        assert red(shop) == expected
        shop.copy()
    assert incomplete_tabs(shop.store.data) == [] and len(shop.entries()) == 8


def test_f10_over_f8_finishes_all_tabs(shop):
    for n, name in enumerate(NAMES):
        shop.put(name, 0, thing(n))
    shop.record("Solo 1", key="F8")
    shop.key("F8", "Solo 2"), shop.key("F10")
    assert shop.view.left == ("Solo 1", "Solo 2", "Guild 1", "Guild 2")
    shop.copy()
    shop.record("Solo 1", "Guild 1", "Guild 2", key="F10")
    assert shop.flow.mode is None and shop.view.message.startswith("All 4 tabs recorded")


@pytest.mark.parametrize("keys,mode", [(("F8", "F7"), None), (("F10", "F7"), None), (("F10", "F8"), "current"),
                                       (("F8", "F10"), "all"), (("F10",), "all"), (("F8",), "current")])  # fmt: skip
def test_restart_remembers_which_key_was_last(shop, keys, mode):
    shop.put("Solo 1", 0, A), shop.put("Solo 1", 1, B, 90)
    for key in keys:
        shop.key(key)
    shop.copy(0)
    shop.start()
    assert shop.flow.mode == mode
    shop.key(keys[-1])
    assert (green(shop), red(shop)) == ([0], [1])


def test_copy_in_another_tab_is_never_recorded_for_the_first(shop):
    shop.put("Solo 1", 0, A), shop.put("Solo 2", 0, B)
    for key in MODES:
        shop.key(key, "Solo 1")
        shop.go("Solo 2")
        shop.copy(0)
        assert shop.entries() == []


# Found by an adversarial review


def test_lookalikes_that_traded_places_get_no_wrong_label(shop):
    """A cancelled F8 found one of them in the other's slot, so the other slot cannot hold it too."""
    shop.put("Solo 2", 0, item(A.name, stat="9% Mana")), shop.put("Solo 1", 0, A), shop.put("Solo 1", 1, B)
    shop.record("Solo 2", "Solo 1")
    shop.tabs["Solo 1"] = {0: (10, B), 1: (10, A)}
    shop.key("F8"), shop.copy(0), shop.key("F7")
    assert red(shop) == [1]
    shop.copy(1)
    assert red(shop) == [] and len(shop.entries("Solo 1")) == 2
    shop.check_sales()
    shop.sell("Solo 1", 1)
    assert shop.check_sales() == [HOVER]


@pytest.mark.parametrize("again", ["F8", "price"])
def test_identical_items_in_two_tabs_are_not_taken_for_a_move(shop, again):
    """Both were seen in their tabs, so the one that left was sold."""
    shop.put("Guild 1", 0, A), shop.put("Guild 2", 0, A)
    shop.record("Guild 1", "Guild 2")
    shop.key("F7", "Guild 1")
    if again == "F8":
        shop.record("Guild 2")
    else:
        for price in ("11 chaos", "10 chaos"):
            shop.put("Guild 2", 0, thing(1, price)), shop.key("F7", "Guild 2"), shop.copy(0)
    shop.sell("Guild 1", 0)
    shop.key("F7", "Guild 1")
    assert "1 item gone" in shop.view.message and shop.check_sales() == [HOVER]


def test_cancelled_f8_sends_nobody_through_the_whole_tab_again(shop):
    shop.put("Solo 1", 0, A), shop.put("Solo 1", 1, B, 90), shop.put("Solo 2", 0, C)
    shop.record("Solo 2", "Solo 1")
    shop.sell("Solo 1", 1)
    shop.key("F8"), shop.check_sales()
    step = next_step(shop.store.data, {"check": "F7", "record_tab": "F8", "record_all": "F10"})
    assert "press F7 and copy each red item" in step.text
    shop.key("F7")
    assert incomplete_tabs(shop.store.data) == []


# Random players


class Player:
    """Does anything in any order. `ever` remembers in which tabs the app saw an item, `moved` what left its tab."""

    def __init__(self, shop, seed):
        self.shop, self.chance, self.number = shop, random.Random(seed), 0
        self.ever, self.moved, self.copied, self.pressed = {}, set(), {}, -1

    def step(self):
        do = self.chance.choice(("key",) * 4 + ("copy",) * 9 + ("add", "add", "sell", "price", "move", "take", "sales",
                                 "go", "go", "restart", "refused"))  # fmt: skip
        getattr(self, do)()
        return do

    def slot(self):
        full = [(name, col) for name, slots in self.shop.tabs.items() for col in slots]
        return self.chance.choice(full) if full else None

    def free(self):
        name = self.chance.choice(list(self.shop.tabs))
        cols = [c for c in range(12) if c not in self.shop.tabs[name]]
        return (name, self.chance.choice(cols)) if cols else None

    def key(self, refused=False):
        key = self.chance.choice(tuple(MODES))
        before = self.shop.flow.mode
        self.shop.key(key, refused=refused)
        self.pressed = self.pressed if refused else self.shop.minute
        mode, slots = self.shop.flow.mode, self.shop.tabs[self.shop.open]
        if refused:
            goes_on = before and (before == MODES[key] or key == "F10")
            assert mode == (MODES[key] if goes_on else None) and not self.shop.flow.recorder.active
            return
        assert mode in (MODES[key], None)
        assert sorted(red(self.shop) + green(self.shop)) == sorted(slots)
        if MODES[key]:
            assert mode or not red(self.shop)
        else:
            known = {i.col for i in self.here() if i.item}
            assert set(green(self.shop)) == known

    def refused(self):
        self.key(refused=True)

    def here(self):
        data = self.shop.store.data
        return [i for i in data.items if i.tab_name == self.shop.open and i.state == "present"]

    def copy(self):
        slots, flow = self.shop.tabs[self.shop.open], self.shop.flow
        if not slots:
            return
        wanted = [c for c in red(self.shop) if c in slots] if self.shop.view else []
        col = self.chance.choice(wanted or sorted(slots))
        real, active, before = slots[col][1], flow.recorder.active, repr(self.shop.store.data)
        first = next((i.item for i in self.here() if i.col == col and i.recorded_at == at(self.pressed)), None)
        self.shop.copy(col)
        if first and first.name != real.name and first.name not in {i.item.name for i in self.here() if i.item}:
            self.forget(first.name)  # two copies on one slot after one key: the second corrects the first
        if not active:
            assert repr(self.shop.store.data) == before
        elif any(i.item is real and i.col == col for i in self.here()):
            self.ever.setdefault(real.name, set()).add(self.shop.open)
            self.copied[self.shop.open, col] = real

    def forget(self, name):
        self.ever[name].discard(self.shop.open)
        if not self.ever[name]:
            del self.ever[name]

    def add(self):
        if place := self.free():
            self.number += 1
            self.shop.put(*place, thing(self.number), self.chance.choice((10, 90, 200)))

    def sell(self):
        if place := self.slot():
            self.shop.sell(*place)

    def take(self):
        if place := self.slot():
            name, col = place
            del self.shop.tabs[name][col]

    def price(self):
        if place := self.slot():
            name, col = place
            shade, old = self.shop.tabs[name][col]
            number = next(n for n in range(self.number + 1) if thing(n).name == old.name)
            self.shop.put(name, col, thing(number, f"{self.chance.randint(1, 30)} chaos"), shade)

    def move(self):
        place, free = self.slot(), self.free()
        if place and free:
            name, col = place
            self.shop.tabs[free[0]][free[1]] = moved = self.shop.tabs[name].pop(col)
            self.moved.add(moved[1].name)

    def sales(self):
        self.shop.check_sales()

    def go(self):
        self.shop.go(self.chance.choice(list(self.shop.tabs)))

    def restart(self):
        mode = self.shop.flow.mode
        self.shop.start()
        self.shop.view = None
        assert self.shop.flow.mode == mode

    def check(self):
        data = self.shop.store.data
        places_ = [(i.tab_name, i.col, i.row) for i in data.items if i.state == "present"]
        assert len(places_) == len(set(places_)), "two items in one slot"
        assert len({i.id for i in data.items}) == len(data.items)
        for i in data.items:
            if i.item and i.state == "present":
                assert self.copied[i.tab_name, i.col].raw == i.item.raw, "not what was copied there"
        for name, tabs in self.ever.items():
            entries = [i for i in data.items if i.item and i.item.name == name]
            assert entries, "a copied item was lost"
            assert {i.tab_name for i in entries} <= tabs
        for sale, (tab, sold) in zip(reversed(data.sales), self.shop.sold, strict=False):
            assert canonical(sale.name) == canonical(sold.name)
            if sale.label in NAMES:
                assert sale.label in self.ever.get(sold.name, ()), "a tab was guessed"
                assert sale.label == tab or sold.name in self.moved, "wrong tab"
        sold_ids = [s.item_id for s in data.sales if s.item_id]
        assert len(sold_ids) == len(set(sold_ids)), "one item sold twice"
        assert {i.state for i in data.items if i.id in sold_ids} <= {"sold"}
        assert len(price_list(data)) == sum(i.item is not None for i in data.items)


@pytest.mark.parametrize("seed", range(40))
def test_random_player(shop, seed, monkeypatch):
    monkeypatch.setattr("ledger.store.os.fsync", lambda _: None)  # only speed
    player, done = Player(shop, seed), []
    for _ in range(6):
        player.add()
    for _ in range(150):
        done.append(player.step())
        player.check()
    assert Store(shop.path).data == shop.store.data, done
