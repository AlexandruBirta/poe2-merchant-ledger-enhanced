import pytest
from helpers import at, cell, item, reading

from ledger.flow import Flow
from ledger.recording import Recorder
from ledger.store import Store

STRIP = ("Solo 2", "Solo 3", "Guild 1")
A, B = item("Glyph Scar Sapphire"), item("Bramble Shard Emerald")
ONE, TWO = cell(0), cell(1, shade=90)


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "data.json")


@pytest.fixture
def flow(store):
    return Flow(Recorder(store), store, {"record_tab": "F8", "record_all": "F10"}.get)


def tab(name, *items, strip=STRIP):
    return reading(name, *items, strip=strip)


def places(grid_items):
    return [(g.col, g.row) for g in grid_items]


def states(view):
    return [b.state for b in view.bars]


def finish(flow, name, minute, strip=STRIP):
    flow.record("all", tab(name, ONE, strip=strip), at(minute))
    return flow.copy(A, (0, 0), True)


def test_current_ends_after_last_item(flow):
    flow.record("current", tab("Solo 2", ONE, TWO), at(0))
    flow.copy(A, (0, 0), True)
    view = flow.copy(B, (1, 0), True)
    assert (view.running, flow.mode, view.bars, view.red, len(view.green)) == (False, None, (), (), 2)
    assert view.message == "Solo 2 complete: 2 items"


def test_check_is_quick_check(flow):
    view = flow.check(tab("Solo 2", ONE), at(0))
    assert view.bars == () and flow.mode is None and places(view.red) == [(0, 0)] and view.running


def test_quick_check_without_new_items_ends_at_once(flow):
    finish(flow, "Solo 2", 0)
    flow.stop()
    assert not flow.check(tab("Solo 2", ONE), at(5)).running


def test_record_again_continues(flow):
    flow.record("current", tab("Solo 2", ONE, TWO), at(0))
    flow.copy(A, (0, 0), True)
    assert places(flow.record("current", tab("Solo 2", ONE, TWO), at(1)).green) == [(0, 0)]


def test_record_after_completion_starts_fresh(flow):
    flow.record("current", tab("Solo 2", ONE), at(0))
    flow.copy(A, (0, 0), True)
    assert places(flow.record("current", tab("Solo 2", ONE), at(1)).red) == [(0, 0)]


def test_current_on_another_tab_starts_there(flow, store):
    flow.record("current", tab("Solo 2", ONE, TWO), at(0))
    flow.copy(A, (0, 0), True)
    assert places(flow.record("current", tab("Solo 3", ONE), at(1)).red) == [(0, 0)]
    assert not store.data.tabs[0].complete and store.data.items[0].item == A


def test_switching_mode_keeps_green_items(flow):
    flow.record("current", tab("Solo 2", ONE, TWO), at(0))
    flow.copy(A, (0, 0), True)
    flow.make_way("all")
    view = flow.record("all", tab("Solo 2", ONE, TWO), at(1))
    assert places(view.green) == [(0, 0)] and flow.mode == "all" and view.bars


def test_stop(flow, store):
    flow.record("all", tab("Solo 2", ONE, TWO), at(0))
    flow.copy(A, (0, 0), True)
    view = flow.stop()
    assert flow.mode is None and not view.running and store.data.items[0].item == A


def test_bars(flow):
    view = flow.record("all", tab("Solo 3", ONE), at(0))
    assert states(view) == ["todo", "current", "todo"]
    assert (view.bars[1].x, view.bars[1].right) == (172, 272)


def test_completed_tab_turns_done(flow):
    view = finish(flow, "Solo 2", 0)
    assert states(view) == ["done", "todo", "todo"] and view.running
    assert view.left == ("Solo 1", "Solo 3", "Guild 1")


def test_recorded_tab_is_todo_in_a_new_round(flow):
    finish(flow, "Solo 2", 0)
    flow.stop()
    assert states(flow.record("all", tab("Solo 3", ONE), at(5))) == ["todo", "current", "todo"]


def test_empty_tab_is_done_at_once(flow):
    assert states(flow.record("all", tab("Solo 2"), at(0))) == ["done", "todo", "todo"]


def test_hidden_tabs_are_known_from_numbers(flow):
    assert "Solo 1" in flow.record("all", tab("Solo 2", ONE), at(0)).left


def test_higher_tab_is_added_when_seen(flow):
    flow.record("all", tab("Solo 2", ONE), at(0))
    view = flow.record("all", tab("Solo 3", ONE, strip=("Solo 3", "Guild 1", "Guild 2")), at(1))
    assert view.left == ("Solo 1", "Solo 2", "Solo 3", "Guild 1", "Guild 2")


def test_ends_when_nothing_is_left(flow):
    strip = ("Solo 1", *STRIP)
    for minute, name in enumerate(strip):
        view = finish(flow, name, minute, strip)
    assert not view.running and flow.mode is None and "All 4 tabs recorded" in view.message


def test_skipped_tab_is_not_expected(flow):
    flow.skip("Solo 1")
    assert "Solo 1" not in flow.record("all", tab("Solo 2", ONE), at(0)).left


def test_skipping_the_last_one_ends_the_round(flow):
    for minute, name in enumerate(STRIP):
        finish(flow, name, minute)
    assert flow.mode == "all"
    flow.skip("Solo 1")
    assert flow.mode is None


def test_leaving_unfinished_tab_keeps_it_todo(flow):
    flow.record("all", tab("Solo 2", ONE, TWO), at(0))
    flow.copy(A, (0, 0), True)
    assert states(flow.record("all", tab("Solo 3", ONE), at(1))) == ["todo", "current", "todo"]
    assert places(flow.record("all", tab("Solo 2", ONE, TWO), at(2)).green) == [(0, 0)]


def test_leave_grid_keeps_bars(flow):
    before = flow.record("all", tab("Solo 2", ONE), at(0))
    view = flow.leave_grid()
    assert (view.red, view.green, view.bars) == ((), (), before.bars) and view.running
    assert flow.copy(A, (0, 0), True).green == ()


def test_round_survives_restart(flow, store):
    finish(flow, "Solo 2", 0)
    again = Store(store.path)
    view = Flow(Recorder(again), again).record("all", tab("Solo 3", ONE), at(9))
    assert states(view) == ["done", "current", "todo"]


def test_removed_tab_is_forgotten(flow, store):
    finish(flow, "Solo 2", 0)
    sold = store.data.items[0]
    flow.record("all", tab("Solo 2", ONE, TWO), at(3))
    sold.state = "sold"
    flow.skip("Solo 2")
    assert [i.state for i in store.data.items] == ["sold"]  # the other one was never copied
    assert next(t for t in store.data.tabs if t.name == "Solo 2").skipped
    assert not flow.recorder.active


def test_items_of_a_removed_tab_may_have_been_sold(flow, store):
    """One of them can have sold before the tab was renamed or removed."""
    finish(flow, "Solo 2", 0)
    finish(flow, "Guild 1", 1)
    others = [i for i in store.data.items if i.tab_name == "Guild 1"]
    flow.skip("Solo 2")
    left = [i for i in store.data.items if i.tab_name == "Solo 2"]
    assert left and all(i.state == "gone" and i.gone_at for i in left)
    assert others and all(i.state == "present" for i in others)


def test_renamed_tab_recorded_first_keeps_no_copies(flow, store):
    finish(flow, "Solo 2", 0)
    finish(flow, "Solo 3", 5)
    count = len([i for i in store.data.items if i.tab_name == "Solo 3"])
    flow.skip("Solo 2")
    assert [i.tab_name for i in store.data.items if i.item and i.state == "present"] == ["Solo 3"] * count


# Found by breaking the code on purpose


def test_finished_recording_stays_finished_after_a_restart(flow, store):
    flow.record("current", tab("Solo 2", ONE), at(0))
    flow.copy(A, (0, 0), True)
    assert flow.mode is None and Store(store.path).data.round is None


def test_after_the_last_item_only_prices_may_change(flow):
    flow.record("current", tab("Solo 2", ONE), at(0))
    flow.copy(A, (0, 0), True)
    assert flow.recorder.active and flow.recorder.only_prices
    assert "another item" in flow.copy(B, (0, 0), True).message


def test_empty_tab_leaves_nothing_to_copy(flow):
    """Without items no copy can count, so the clipboard must not be read any more."""
    flow.record("current", tab("Solo 2"), at(0))
    assert not flow.recorder.active


def test_removing_another_tab_goes_on_with_this_one(flow, store):
    flow.record("current", tab("Solo 2", ONE, TWO), at(0))
    flow.skip("Solo 1")
    assert flow.mode == "current" and Store(store.path).data.round
    assert flow.skip("Solo 2").message == "Recording stopped. Everything copied is kept" and flow.mode is None


def test_tabs_left_are_named_only_while_all_are_recorded(flow):
    flow.record("current", tab("Solo 2", ONE), at(0))
    assert flow.skip("Solo 1").left == ()


@pytest.mark.parametrize("cell_,steady,why", [((5, 5), True, "over an item"), ((0, 0), False, "mouse still")])
def test_copy_that_cannot_count_is_refused_before_it_is_read(flow, cell_, steady, why):
    flow.record("current", tab("Solo 2", ONE), at(0))
    assert why in flow.refuse_copy(cell_, steady).message
    assert flow.refuse_copy((0, 0), True) is None


# The latest key counts


@pytest.mark.parametrize("mode", ["current", "all"])
def test_check_ends_a_recording(flow, store, mode):
    """What was known before the recording is green again, only new items are red."""
    finish(flow, "Solo 2", 0)
    flow.stop()
    flow.record(mode, tab("Solo 2", ONE), at(5))
    flow.make_way(None)
    view = flow.check(tab("Solo 2", ONE, TWO), at(6))
    assert flow.mode is None and Store(store.path).data.round is None
    assert (places(view.green), places(view.red), view.bars, view.left) == ([(0, 0)], [(1, 0)], (), ())
    assert not flow.copy(B, (1, 0), True).red and store.data.tabs[0].complete


def test_items_never_copied_stay_red_after_a_cancelled_recording(flow):
    flow.record("current", tab("Solo 2", ONE, TWO), at(0))
    flow.copy(A, (0, 0), True)
    flow.make_way(None)
    view = flow.check(tab("Solo 2", ONE, TWO), at(1))
    assert (places(view.green), places(view.red)) == ([(0, 0)], [(1, 0)])


def test_record_tab_ends_record_all(flow):
    """Also a tab that was finished a moment ago is recorded again, and after it nothing is left to do."""
    finish(flow, "Solo 2", 0)
    flow.make_way("current")
    view = flow.record("current", tab("Solo 2", ONE), at(5))
    assert (flow.mode, places(view.red), view.bars, view.left) == ("current", [(0, 0)], (), ())
    view = flow.copy(A, (0, 0), True)
    assert flow.mode is None and not view.running


@pytest.mark.parametrize("running,pressed", [("current", "current"), ("all", "all"), ("current", "all")])
def test_same_key_and_record_all_go_on(flow, running, pressed):
    flow.record(running, tab("Solo 2", ONE, TWO), at(0))
    flow.copy(A, (0, 0), True)
    assert not flow.make_way(pressed)
    assert places(flow.record(pressed, tab("Solo 2", ONE, TWO), at(1)).green) == [(0, 0)] and flow.mode == pressed
