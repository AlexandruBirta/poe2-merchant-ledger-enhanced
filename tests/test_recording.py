import io
from dataclasses import replace

import pytest
from helpers import at, cell, item, reading
from PIL import Image

from ledger.flow import Flow
from ledger.ocr import ReadError
from ledger.recording import Recorder
from ledger.store import Round, Store

A, B, C = item("Glyph Scar Sapphire"), item("Bramble Shard Emerald", "5 divine"), item("Doom Loop Ruby", None)


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "data.json")


@pytest.fixture
def rec(store):
    return Recorder(store)


def full(store, minute=0):
    store.data.round = Round("current", at(minute))


def record(rec, name, *pairs, minute=0):
    """Record a tab completely: pairs of grid item and copied item."""
    rec.press(reading(name, *(c for c, _ in pairs)), at(minute))
    for c, i in pairs:
        out = rec.copy(i, (c.col, c.row), True)
    return out


def states(store):
    return sorted((i.item.name if i.item else None, i.tab_name, i.state) for i in store.data.items)


def places(grid_items):
    return [(g.col, g.row) for g in grid_items]


def test_new_tab_is_created_without_questions(store, rec):
    full(store)
    out = rec.press(reading("Guild 3", cell(0), cell(1, shade=90)), at(0))
    tab = store.data.tabs[0]
    assert (tab.name, tab.group, tab.complete, out.tab_id) == ("Guild 3", "GUILD", False, tab.id)
    assert places(out.red) == [(0, 0), (1, 0)] and out.green == ()


def test_known_tab_is_found_by_name(store, rec):
    full(store)
    first = rec.press(reading("Guild 3", cell(0)), at(0)).tab_id
    rec.press(reading("Solo 1"), at(1))
    assert rec.press(reading("Guild 3", cell(0)), at(2)).tab_id == first
    assert len(store.data.tabs) == 2


# full recording


def test_every_item_turns_red_again(store, rec):
    full(store)
    record(rec, "Guild 3", (cell(0), A), (cell(1, shade=90), B))
    full(store, 10)
    out = rec.press(reading("Guild 3", cell(0), cell(1, shade=90)), at(10))
    assert len(out.red) == 2 and not out.complete and not store.data.tabs[0].complete


def test_copy_turns_one_item_green(store, rec):
    full(store)
    rec.press(reading("Guild 3", cell(0), cell(1, shade=90)), at(0))
    out = rec.copy(A, (0, 0), True)
    assert (out.message, places(out.green), places(out.red)) == ("Guild 3: 1 of 2", [(0, 0)], [(1, 0)])
    assert Store(store.path).data.items[0].item == A


def test_complete_only_when_all_green(store, rec):
    full(store)
    rec.press(reading("Guild 3", cell(0), cell(1, shade=90)), at(0))
    assert not rec.copy(A, (0, 0), True).complete and not store.data.tabs[0].complete
    out = rec.copy(B, (1, 0), True)
    assert out.complete and store.data.tabs[0].complete and out.message == "Guild 3 complete: 2 items"


def test_pressing_again_continues(store, rec):
    full(store)
    r = reading("Guild 3", cell(0), cell(1, shade=90))
    rec.press(r, at(0))
    rec.copy(A, (0, 0), True)
    out = rec.press(r, at(5))
    assert places(out.green) == [(0, 0)] and places(out.red) == [(1, 0)]


def test_restart_continues(store, rec):
    full(store)
    r = reading("Guild 3", cell(0), cell(1, shade=90))
    rec.press(r, at(0))
    rec.copy(A, (0, 0), True)
    out = Recorder(Store(store.path)).press(r, at(5))
    assert places(out.green) == [(0, 0)] and places(out.red) == [(1, 0)]


def test_old_data_kept_until_copied(store, rec):
    full(store)
    record(rec, "Guild 3", (cell(0), A))
    full(store, 10)
    rec.press(reading("Guild 3", cell(0)), at(10))
    assert store.data.items[0].item == A


def test_same_item_new_price_is_updated(store, rec):
    full(store)
    record(rec, "Guild 3", (cell(0), A))
    full(store, 10)
    record(rec, "Guild 3", (cell(0), item(price="7 chaos")), minute=10)
    assert states(store) == [(A.name, "Guild 3", "present")]
    assert store.data.items[0].item.price.amount == 7


def test_lookalike_swap_is_found(store, rec):
    full(store)
    record(rec, "Guild 3", (cell(0), A))
    full(store, 10)
    record(rec, "Guild 3", (cell(0), B), minute=10)
    assert states(store) == [(B.name, "Guild 3", "present"), (A.name, "Guild 3", "gone")]


@pytest.mark.parametrize("shades", [(10, 10), (10, 90)])
def test_two_items_trading_places_is_no_sale(store, rec, shades):
    first, second = shades
    full(store)
    record(rec, "Guild 3", (cell(0, shade=first), A), (cell(1, shade=second), B))
    full(store, 10)
    record(rec, "Guild 3", (cell(0, shade=second), B), (cell(1, shade=first), A), minute=10)
    assert states(store) == [(B.name, "Guild 3", "present"), (A.name, "Guild 3", "present")]


def test_correcting_a_copy_is_no_sale(store, rec):
    full(store)
    rec.press(reading("Guild 3", cell(0)), at(0))
    rec.copy(B, (0, 0), True)
    rec.copy(A, (0, 0), True)
    assert states(store) == [(A.name, "Guild 3", "present")]


# quick check


def test_quick_check_reds_only_new_items(store, rec):
    full(store)
    record(rec, "Guild 3", (cell(0), A))
    store.data.round = None
    out = rec.press(reading("Guild 3", cell(0), cell(1, shade=90)), at(10))
    assert places(out.red) == [(1, 0)] and places(out.green) == [(0, 0)]
    assert not store.data.tabs[0].complete
    assert rec.copy(B, (1, 0), True).complete


def test_quick_check_after_an_interrupted_recording_is_as_before_it(store, rec):
    """Nothing was lost, so F7 does not ask for known items again."""
    full(store)
    record(rec, "Guild 3", (cell(0), A))
    full(store, 10)
    rec.press(reading("Guild 3", cell(0)), at(10))
    store.data.round = None
    assert rec.press(reading("Guild 3", cell(0)), at(11)).complete


def test_quick_check_marks_empty_slots(store, rec):
    full(store)
    record(rec, "Guild 3", (cell(0), A), (cell(1, shade=90), C))
    store.data.round = None
    out = rec.press(reading("Guild 3"), at(10))
    assert [(s.place.col, s.text) for s in out.sold] == [(0, "10 chaos"), (1, "no price")]


def test_quick_check_keeps_marks_when_repeated(store, rec):
    full(store)
    record(rec, "Guild 3", (cell(0), A), (cell(1, shade=90), B))
    store.data.round = None
    rec.press(reading("Guild 3", cell(1, shade=90)), at(10))
    again = rec.press(reading("Guild 3", cell(1, shade=90)), at(11))
    assert [s.text for s in again.sold] == ["10 chaos"]
    assert [i.state for i in store.data.items].count("gone") == 1
    full(store, 20)
    rec.press(reading("Guild 3", cell(1, shade=90)), at(20))
    store.data.round = None
    assert rec.press(reading("Guild 3", cell(1, shade=90)), at(21)).sold == ()


def test_quick_check_marks_sales_already_found_in_history(store, rec):
    full(store)
    record(rec, "Guild 3", (cell(0), A))
    store.data.round = None
    store.data.items[0].state = "sold"
    assert [s.text for s in rec.press(reading("Guild 3"), at(10)).sold] == ["10 chaos"]


def test_no_mark_on_a_filled_place(store, rec):
    full(store)
    record(rec, "Guild 3", (cell(0), A))
    store.data.round = None
    assert rec.press(reading("Guild 3", cell(0, shade=200)), at(10)).sold == ()


# both


def test_recorded_exactly_once(store, rec):
    full(store)
    rec.press(reading("Guild 3", cell(0), cell(1, shade=90)), at(0))
    rec.copy(A, (0, 0), True)
    assert rec.copy(A, (0, 0), True).message == "Guild 3: 1 of 2"
    assert len(store.data.items) == 2


def test_moving_mouse_is_refused(store, rec):
    rec.press(reading("Guild 3", cell(0)), at(0))
    out = rec.copy(A, (0, 0), False)
    assert "Hold the mouse still" in out.message and len(out.red) == 1


def test_identical_text_needs_second_press(store, rec):
    rec.press(reading("Guild 3", cell(0), cell(1)), at(0))
    rec.copy(A, (0, 0), True)
    assert len(rec.copy(A, (1, 0), True).red) == 1
    assert rec.copy(A, (1, 0), True).complete


def test_identical_confirmation_is_per_place(store, rec):
    rec.press(reading("Guild 3", cell(0), cell(1), cell(2)), at(0))
    rec.copy(A, (0, 0), True)
    rec.copy(A, (1, 0), True)
    assert len(rec.copy(A, (2, 0), True).red) == 2


def test_identical_check_ignores_items_still_red(store, rec):
    full(store)
    record(rec, "Guild 3", (cell(0), A), (cell(1), B))
    full(store, 10)
    rec.press(reading("Guild 3", cell(0), cell(1)), at(10))
    assert places(rec.copy(A, (1, 0), True).green) == [(1, 0)]


def test_any_cell_of_a_big_item(store, rec):
    rec.press(reading("Guild 3", cell(0, w=2, h=2)), at(0))
    assert rec.copy(item(kind="Helmets"), (1, 1), True).complete


@pytest.mark.parametrize("copied,place", [(A, (5, 5)), (A, None), (item(kind="Rings"), (0, 0))])
def test_copy_refused(store, rec, copied, place):
    rec.press(reading("Guild 3", cell(0, w=2, h=2)), at(0))
    out = rec.copy(copied, place, True)
    assert out.message and store.data.items[0].item is None


def test_copy_without_press_is_refused(store, rec):
    assert rec.copy(A, (0, 0), True).message and store.data.items == []


def test_pause_refuses_copies(store, rec):
    rec.press(reading("Guild 3", cell(0)), at(0))
    assert "press the key again" in rec.pause().message
    assert not rec.active
    rec.copy(A, (0, 0), True)
    assert store.data.items[0].item is None


def test_missing_item_is_assumed_sold(store, rec):
    full(store)
    record(rec, "Guild 3", (cell(0), A), (cell(1, shade=90), B))
    out = rec.press(reading("Guild 3", cell(1, shade=90)), at(30))
    gone = store.data.items[0]
    assert (gone.state, gone.item, gone.tab_name, gone.last_seen, gone.gone_at) == ("gone", A, "Guild 3", at(0), at(30))
    assert "1 item gone, assumed sold" in out.message


def test_message_reports_assumed_sales(store, rec):
    full(store)
    record(rec, "Guild 3", (cell(0), A), (cell(1, shade=90), B))
    assert rec.press(reading("Guild 3"), at(30)).message.startswith("Guild 3: 2 items gone, assumed sold")


def test_vanished_unrecorded_items_are_counted(store, rec):
    rec.press(reading("Guild 3", cell(0)), at(0))
    out = rec.press(reading("Guild 3"), at(5))
    assert "1 item without details also gone" in out.message and store.data.items == []


def test_replaced_item(store, rec):
    full(store)
    record(rec, "Guild 3", (cell(0), A))
    out = rec.press(reading("Guild 3", cell(0, shade=200)), at(5))
    assert places(out.red) == [(0, 0)]
    assert [(i.item, i.state) for i in store.data.items] == [(A, "gone"), (None, "present")]


def test_sold_item_place_turns_red(store, rec):
    full(store)
    record(rec, "Guild 3", (cell(0), A))
    store.data.items[0].state = "sold"
    out = rec.press(reading("Guild 3", cell(0)), at(5))
    assert places(out.red) == [(0, 0)] and len(store.data.items) == 2


@pytest.mark.parametrize("gap_seen_first", [True, False])
def test_moved_item_is_not_kept_twice(store, rec, gap_seen_first):
    full(store)
    record(rec, "Guild 3", (cell(0), A))
    steps = [lambda: rec.press(reading("Guild 3"), at(20)), lambda: record(rec, "Guild 1", (cell(4), A), minute=10)]
    for step in steps if gap_seen_first else reversed(steps):
        step()
    assert states(store) == [(A.name, "Guild 1", "present")]


@pytest.mark.parametrize("gap_seen_first", [True, False])
def test_moved_or_equal_item_in_the_other_group_stays_open(store, rec, gap_seen_first):
    """Nobody can tell a move from a sale and an equal item, so both stay candidates until the next full check."""
    full(store)
    record(rec, "Guild 3", (cell(0), A))
    steps = [lambda: rec.press(reading("Guild 3"), at(20)), lambda: record(rec, "Solo 1", (cell(4), A), minute=10)]
    for step in steps if gap_seen_first else reversed(steps):
        step()
    assert states(store) == [(A.name, "Guild 3", "gone"), (A.name, "Solo 1", "present")]


def test_equal_items_without_stats_are_not_taken_for_moved(store, rec, ee2_items):
    from ledger.items import parse_item

    gem = parse_item(next(t for t in ee2_items if "Uncut Skill Gem" in t))
    full(store)
    record(rec, "Guild 3", (cell(0), gem))
    rec.press(reading("Guild 3"), at(5))
    record(rec, "Solo 1", (cell(0), gem), minute=10)
    assert [s[1:] for s in states(store)] == [("Guild 3", "gone"), ("Solo 1", "present")]


def test_lookalike_found_by_copying_a_green_item(store, rec):
    full(store)
    record(rec, "Guild 3", (cell(0), A))
    store.data.round = None
    record(rec, "Guild 3", (cell(0), B), minute=10)
    assert states(store) == [(B.name, "Guild 3", "present"), (A.name, "Guild 3", "gone")]


def test_equal_twin_sold_in_the_same_tab(store, rec):
    full(store)
    rec.press(reading("Guild 3", cell(0), cell(1)), at(0))
    for place in ((0, 0), (1, 0), (1, 0)):
        rec.copy(A, place, True)
    store.data.round = None
    assert "1 item gone" in rec.press(reading("Guild 3", cell(1)), at(10)).message


def test_empty_tab_is_complete(store, rec):
    full(store)
    assert rec.press(reading("Guild 3"), at(0)).complete


def dimmed(c, share):
    with Image.open(io.BytesIO(c.icon)) as picture:
        data = io.BytesIO()
        picture.point(lambda v: round(v * share)).save(data, "PNG")
    return replace(c, icon=data.getvalue())


@pytest.mark.parametrize("share", [0.4, 0.6, 0.8, 1.2])
def test_darker_or_brighter_picture_is_no_sale(store, rec, share):
    cells = [cell(n, shade=60 + 25 * n) for n in range(5)]
    record(rec, "Solo 7", *((c, item(f"Glyph Scar{c.col} Sapphire")) for c in cells))
    with pytest.raises(ReadError, match="Highlight Items"):
        rec.press(reading("Solo 7", *(dimmed(c, share) for c in cells)), at(5))
    assert all(i.state == "present" for i in store.data.items)


def test_dimmed_picture_does_not_start_a_round(store, rec):
    cells = [cell(n, shade=60 + 25 * n) for n in range(5)]
    record(rec, "Solo 7", *((c, item(f"Glyph Scar{c.col} Sapphire")) for c in cells))
    with pytest.raises(ReadError):
        Flow(rec, store).record("current", reading("Solo 7", *(dimmed(c, 0.5) for c in cells)), at(5))
    assert store.data.round is None


def test_two_dimmed_items_are_noticed(store, rec):
    cells = [cell(n, shade=60 + 25 * n) for n in range(6)]
    record(rec, "Solo 7", *((c, item(f"Glyph Scar{c.col} Sapphire")) for c in cells))
    with pytest.raises(ReadError, match="Highlight Items"):
        rec.press(reading("Solo 7", *(dimmed(c, 0.4) if c.col < 2 else c for c in cells)), at(5))
    assert all(i.state == "present" for i in store.data.items)


# Small conditions that decide what counts as seen, sold or moved


def test_seen_again_is_remembered(store, rec):
    record(rec, "Guild 3", (cell(0), A))
    rec.press(reading("Guild 3", cell(0)), at(30))
    assert store.data.items[0].last_seen == at(30) and store.data.tabs[0].checked_at == at(30)


def test_skipped_tab_that_is_opened_exists(store, rec):
    record(rec, "Guild 3", (cell(0), A))
    store.data.tabs[0].skipped = True
    rec.press(reading("Guild 3", cell(0)), at(5))
    assert not store.data.tabs[0].skipped


def test_other_light_is_compared_within_the_tab_only(store, rec):
    """Equal places of other tabs and sold items say nothing about this tab."""
    cells = [cell(n, shade=60 + 25 * n) for n in range(5)]
    record(rec, "Solo 7", *((c, item(f"Glyph Scar{c.col} Sapphire")) for c in cells))
    darker = [dimmed(c, 0.5) for c in cells]
    assert len(rec.press(reading("Solo 8", *darker), at(5)).red) == 5
    for stored in store.data.items:
        stored.state = "sold"
    assert len(rec.press(reading("Solo 7", *darker), at(6)).red) == 5


def test_sold_marks_belong_to_their_tab(store, rec):
    full(store)
    record(rec, "Guild 3", (cell(0), A))
    rec.press(reading("Guild 3"), at(20))
    assert rec.press(reading("Guild 4"), at(21)).sold == ()


def test_one_move_explains_one_missing_item(store, rec):
    """Two equal items left, one equal item appeared: the other one may have been sold."""
    full(store)
    rec.press(reading("Guild 3", cell(0), cell(1)), at(0))
    for col in (0, 1, 1):
        rec.copy(A, (col, 0), True)
    record(rec, "Guild 1", (cell(4), A), minute=10)
    rec.press(reading("Guild 3"), at(20))
    assert sorted(states(store)) == [(A.name, "Guild 1", "present"), (A.name, "Guild 3", "gone")]


def test_mouse_below_an_item_is_not_on_it(store, rec):
    rec.press(reading("Guild 3", cell(0)), at(0))
    assert "hold the mouse over an item" in rec.copy(A, (0, 1), True).message


# New prices without a new recording


def checked(rec, store):
    record(rec, "Solo 1", (cell(0), A), (cell(1, shade=90), B))
    rec.press(reading("Solo 1", cell(0), cell(1, shade=90)), at(5))
    rec.only_prices = True


def test_one_copy_changes_one_price(store, rec):
    checked(rec, store)
    out = rec.copy(item("Glyph Scar Sapphire", "7 chaos"), (0, 0), True)
    assert "new price 7 chaos" in out.message and out.complete
    assert [str(i.item.price.amount) for i in store.data.items] == ["7", "5"]
    assert store.data.items[0].recorded_at == at(5) and len(store.data.items) == 2


def test_same_price_is_told(store, rec):
    checked(rec, store)
    assert "price unchanged" in rec.copy(A, (0, 0), True).message


def test_another_item_changes_nothing_while_only_prices_are_taken(store, rec):
    """It may be an item of the stash, which opens at the same place."""
    checked(rec, store)
    before = store.data.items[0].item
    assert "another item. Record this tab again" in rec.copy(item("Zeal Ruby"), (0, 0), True).message
    assert store.data.items[0].item is before and states(store) == [
        ("Bramble Shard Emerald", "Solo 1", "present"), ("Glyph Scar Sapphire", "Solo 1", "present")]  # fmt: skip


def test_text_without_a_price_keeps_the_price(store, rec):
    checked(rec, store)
    assert "no price" in rec.copy(item("Glyph Scar Sapphire", None), (0, 0), True).message
    assert store.data.items[0].item.price is not None


# Since when an item is for sale


def test_listed_since_the_first_recording(store, rec):
    record(rec, "Solo 1", (cell(0), A))
    record(rec, "Solo 1", (cell(0), item("Glyph Scar Sapphire", "7 chaos")), minute=60)
    assert store.data.items[0].listed_at == at(0)


def test_listed_stays_when_the_item_moves(store, rec):
    record(rec, "Solo 1", (cell(0), A))
    record(rec, "Solo 1", (cell(5), A), minute=60)
    record(rec, "Solo 2", (cell(3), A), minute=90)
    rec.press(reading("Solo 1"), at(95))
    assert [(i.tab_name, i.listed_at) for i in store.data.items] == [("Solo 2", at(0))]


def test_another_item_in_the_slot_is_listed_anew(store, rec):
    record(rec, "Solo 1", (cell(0), A))
    record(rec, "Solo 1", (cell(0), B), minute=60)
    assert {i.item.name: i.listed_at for i in store.data.items}["Bramble Shard Emerald"] == at(60)


# Found by breaking the code on purpose


@pytest.mark.parametrize("kind,w,h", [
    ("Rings", 1, 1), ("Amulets", 1, 1), ("Jewels", 1, 1), ("Belts", 2, 1), ("Helmets", 2, 2), ("Gloves", 2, 2),
    ("Boots", 2, 2), ("Body Armours", 2, 3),
])  # fmt: skip
def test_copied_text_must_fit_the_size_on_the_screen(store, rec, kind, w, h):
    """The mouse can be one item further when the text arrives."""
    rec.press(reading("Guild 3", cell(0, w=w, h=h), cell(4, w=w + 1, h=h), cell(8, w=w, h=h + 1)), at(0))
    for col in (4, 8):
        assert "another item" in rec.copy(item(kind=kind), (col, 0), True).message
    assert places(rec.copy(item(kind=kind), (0, 0), True).green) == [(0, 0)]


def test_every_cell_of_an_item_in_the_middle_counts(store, rec):
    place = cell(5, row=3, w=2, h=3)
    for minute, (col, row) in enumerate((c, r) for c in (5, 6) for r in (3, 4, 5)):
        rec.press(reading(f"Guild {minute + 1}", place), at(minute))
        assert rec.copy(item(kind="Body Armours"), (col, row), True).complete
    rec.press(reading("Solo 1", place), at(9))
    for outside in ((4, 3), (7, 3), (5, 2), (5, 6)):
        assert rec.copy(item(kind="Body Armours"), outside, True).red


def test_moved_item_is_not_reported_as_sold(store, rec):
    full(store)
    record(rec, "Guild 3", (cell(0), A), (cell(1), B))
    store.data.round = None
    record(rec, "Guild 1", (cell(4), A), minute=10)
    assert "sold" not in rec.press(reading("Guild 3", cell(1)), at(20)).message
    assert "1 item gone, assumed sold" in rec.press(reading("Guild 3"), at(30)).message


def test_copying_a_green_twin_again_asks_nothing(store, rec):
    rec.press(reading("Guild 3", cell(0), cell(1), cell(2)), at(0))
    rec.copy(A, (0, 0), True), rec.copy(A, (1, 0), True), rec.copy(A, (1, 0), True)
    assert "same text" not in rec.copy(A, (0, 0), True).message


@pytest.mark.parametrize("col,row,marked", [(1, 0, False), (0, 2, False), (2, 0, True), (0, 3, True)])
def test_mark_of_a_big_item_needs_its_whole_place(store, rec, col, row, marked):
    full(store)
    record(rec, "Guild 3", (cell(0, w=2, h=3), item(kind="Body Armours")))
    store.data.round = None
    assert bool(rec.press(reading("Guild 3", cell(col, row=row, shade=200)), at(10)).sold) == marked
