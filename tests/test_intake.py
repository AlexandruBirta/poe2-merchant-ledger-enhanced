from dataclasses import replace
from decimal import Decimal

import pytest
from helpers import at

from ledger.history import HistoryPage, Row
from ledger.intake import Intake
from ledger.items import Price
from ledger.store import Store


def row(number, price="Chaos Orb"):
    """Different numbers look as different as real names do."""
    letters = "".join("BCDFGHJKMN"[int(d)] * 3 for d in f"{number:03}")
    return Row(f"{letters} Ring", False, Price(Decimal(number % 7 + 1), price), 100, 140, 1200)


def page(sales, offset=0, size=11, filtered=False):
    """Sales are listed newest first."""
    rows = tuple(row(n) if isinstance(n, int) else n for n in sales[offset : offset + size])
    return HistoryPage(rows, filtered, offset == 0, offset + size >= len(sales), float(offset))


def newest_first(high, low=1):
    return list(range(high, low - 1, -1))


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "data.json")


@pytest.fixture
def intake(store):
    return Intake(store)


def numbers(store):
    lookup = {row(n).name: n for n in range(200)}
    return [lookup[s.name] for s in store.data.sales]


def read_all(intake, sales, minute=0, until=None):
    result = None
    for offset in [*range(0, max(0, len(sales) - 11), 8), max(0, len(sales) - 11)]:
        result = intake.add(page(sales, offset), at(minute))
        if offset == until:
            break
    return result


def test_first_check_is_baseline(intake, store):
    result = intake.add(page(newest_first(40)), at(0))
    assert (result.status, result.new_count) == ("end", 0) and "Starting point" in result.message
    intake.add(page(newest_first(40), 8), at(1))
    assert numbers(store) == newest_first(40, 22) and all(s.baseline for s in store.data.sales)


def test_same_page_twice_adds_nothing(intake, store):
    first = intake.add(page(newest_first(40)), at(0))
    again = intake.add(page(newest_first(40)), at(1))
    assert again.sale_ids == first.sale_ids and len(store.data.sales) == 11


def test_few_new_sales(intake, store):
    intake.add(page(newest_first(40)), at(0))
    result = intake.add(page(newest_first(42)), at(9))
    assert (result.status, result.new_count, result.message) == ("reached", 2, "All new sales read")
    assert [s.baseline for s in store.data.sales[:3]] == [False, False, True]
    assert store.data.sales[0].first_seen == at(9) and intake.started_at == at(9)


def test_sixty_new_sales_page_by_page(intake, store):
    read_all(intake, newest_first(40))
    sales, seen = newest_first(100), []
    for offset in range(0, 72, 8):
        seen.append(intake.add(page(sales, offset), at(10)))
        if seen[-1].status == "reached":
            break
    assert [s.status for s in seen] == ["more"] * (len(seen) - 1) + ["reached"]
    assert seen[1].message == "19 new sales read. Keep scrolling" and seen[-1].new_count == 60
    assert numbers(store) == sales and sum(not s.baseline for s in store.data.sales) == 60


def test_every_page_is_saved_at_once(intake, store):
    read_all(intake, newest_first(40))
    read_all(intake, newest_first(100), 10, until=8)
    sales = Store(store.path).data.sales
    assert [s.gap_below for s in sales[:20]] == [False] * 18 + [True, False]


def test_gap_is_filled_at_next_check(store):
    read_all(Intake(store), newest_first(40))
    read_all(Intake(store), newest_first(100), 10, until=8)
    result = read_all(Intake(store), newest_first(103), 20)
    assert numbers(store) == newest_first(103) and not any(s.gap_below for s in store.data.sales)
    assert result.status == "reached"


def test_two_gaps(store):
    read_all(Intake(store), newest_first(30))
    read_all(Intake(store), newest_first(60), 10, until=0)
    read_all(Intake(store), newest_first(90), 20, until=0)
    assert sum(s.gap_below for s in store.data.sales) == 2
    read_all(Intake(store), newest_first(95), 30)
    assert numbers(store) == newest_first(95) and not any(s.gap_below for s in store.data.sales)


def test_end_of_list_closes_gap(intake, store):
    read_all(intake, newest_first(20))
    result = read_all(intake, newest_first(100, 50), 10)
    assert result.status == "end" and not any(s.gap_below for s in store.data.sales)
    assert numbers(store) == newest_first(100, 50) + newest_first(20)


def test_scrolling_past_known_sales_adds_older(intake, store):
    intake.add(page(newest_first(60)), at(0))
    intake.add(page(newest_first(62)), at(5))
    result = intake.add(page(newest_first(62), 8), at(6))
    assert numbers(store) == newest_first(62, 44) and result.status == "reached"


def test_overlap_below_three_is_skipped(intake, store):
    intake.add(page(newest_first(60)), at(0))
    result = intake.add(page(newest_first(60), 9), at(1))
    assert (result.status, result.message) == ("skipped", "Rows were skipped. Scroll up a little")
    assert len(store.data.sales) == 11


def test_jumping_over_a_gap_to_known_sales(intake, store):
    read_all(intake, newest_first(40))
    intake.add(page(newest_first(100)), at(10))
    result = intake.add(page(newest_first(100), 62), at(11))
    assert result.status == "skipped" and None not in result.sale_ids


def test_two_common_rows_with_known_sales_add_no_duplicates(intake, store):
    read_all(intake, newest_first(20))
    sales = newest_first(40)
    for offset in (0, 7, 11, 18):  # the page at 11 ends with the two newest known sales
        result = intake.add(page(sales, offset), at(10))
    assert numbers(store) == sales and result.status == "reached"


@pytest.mark.parametrize("new", [8, 9, 10, 11])
def test_top_page_that_barely_reaches_known_sales(intake, store, new):
    read_all(intake, newest_first(20))
    sales = newest_first(20 + new)
    intake.add(page(sales), at(10))
    assert len(numbers(store)) == len(set(numbers(store)))
    intake.add(page(sales, 4), at(11))
    assert numbers(store) == sales


@pytest.mark.parametrize("offset", [18, 19])
def test_page_that_barely_touches_the_part_above(store, offset):
    read_all(Intake(store), newest_first(20))
    intake, sales = Intake(store), newest_first(43)
    intake.add(page(sales), at(10))
    intake.add(page(sales, 9 - (offset == 19)), at(10))  # read down to row 20 or 19
    intake.add(page(sales, offset), at(10))
    assert len(numbers(store)) == len(set(numbers(store)))


@pytest.mark.parametrize("step", [3, 4, 5, 6, 7, 8])
@pytest.mark.parametrize("known", [11, 19, 35])
def test_any_scroll_step_gives_every_sale_once(store, step, known):
    read_all(Intake(store), newest_first(known))
    intake, sales = Intake(store), newest_first(known + 30)
    for offset in [*range(0, known + 19, step), known + 19]:
        result = intake.add(page(sales, offset), at(10))
    assert numbers(store) == sales and result.status in ("reached", "end")
    assert sum(not s.baseline for s in store.data.sales) == 30


def test_start_below_top(intake, store):
    result = intake.add(page(newest_first(60), 20), at(0))
    assert (result.status, result.message) == ("not_top", "Scroll to the top first") and store.data.sales == []


def test_new_rows_above_known_ones_need_the_top(store):
    read_all(Intake(store), newest_first(40))
    result = Intake(store).add(page(newest_first(50), 4), at(5))
    assert result.status == "not_top" and len(store.data.sales) == 40
    assert result.sale_ids[:6] == (None,) * 6 and None not in result.sale_ids[6:]


def test_known_rows_below_top_are_still_labelled(store):
    read_all(Intake(store), newest_first(40))
    result = Intake(store).add(page(newest_first(40), 10), at(5))
    assert None not in result.sale_ids and len(store.data.sales) == 40


def test_scrolling_back_up_is_fine(intake, store):
    read_all(intake, newest_first(40))
    result = intake.add(page(newest_first(40), 8), at(1))
    assert None not in result.sale_ids and len(store.data.sales) == 40


def test_identical_sales_use_scrollbar(intake, store):
    same = [row(5)] * 30
    intake.add(page(same), at(0))
    intake.add(page(same, 8), at(0))
    assert len(store.data.sales) == 19


def test_identical_sales_without_certainty(intake, store):
    same = [row(5)] * 60
    intake.add(page(same), at(0))
    far = replace(page(same, 8), offset=8.5)
    result = intake.add(far, at(0))
    assert result.status == "ambiguous" and len(store.data.sales) == 11


def test_new_sale_equal_to_the_newest_known_one(intake, store):
    sales = newest_first(40)
    intake.add(page(sales), at(0))
    intake.add(page([40, *sales]), at(5))
    assert numbers(store)[:3] == [40, 40, 39]


def test_sales_arriving_while_scrolling(intake, store):
    intake.add(page(newest_first(60)), at(0))
    intake.add(page(newest_first(61), 8), at(1))
    assert numbers(store) == newest_first(60, 43)


def test_filtered_page_saves_nothing(intake, store):
    result = intake.add(page(newest_first(40), filtered=True), at(0))
    assert result.status == "filtered" and "search" in result.message and store.data.sales == []


def test_unreadable_price_is_saved_without_price_and_filled_later(intake, store):
    shown = page(newest_first(40))
    unread = replace(shown.rows[4], price=None)
    result = intake.add(replace(shown, rows=(*shown.rows[:4], unread, *shown.rows[5:])), at(0))
    assert result.status == "end" and store.data.sales[4].price is None
    assert Store(store.path).data.sales[4].price is None
    intake.add(shown, at(1))
    assert store.data.sales[4].price == shown.rows[4].price and len(store.data.sales) == 11


def test_unreadable_price_does_not_block_the_check(intake, store):
    read_all(intake, newest_first(20))
    sales = [*newest_first(60, 41), replace(row(150), price=None), *newest_first(39)]
    for offset in (0, 8, 16, 24, 32):
        result = intake.add(page(sales, offset), at(5))
    assert result.status == "reached" and len(store.data.sales) == 60


@pytest.mark.parametrize("known,new", [(3, 14), (2, 12), (4, 9), (6, 8), (1, 11)])
def test_equal_sales_in_a_row_are_never_dropped(intake, store, known, new):
    """A run of equal sales crosses the last check and the bottom of the page."""
    old = [row(5)] * known + newest_first(40, 10)
    read_all(intake, old)
    sales = newest_first(110, 101)[: max(new - 7, 3)]
    sales = [*sales, *[row(5)] * (new - len(sales)), *old]
    for offset in range(0, len(sales) - 11, 4):
        result = intake.add(page(sales, offset), at(10))
        if result.status == "reached":
            break
    stored = [s.name for s in store.data.sales]
    shown = [(row(n) if isinstance(n, int) else n).name for n in sales]
    assert result.status == "reached" and stored == shown[: len(stored)]


def test_run_of_equal_sales_is_no_misread_page(intake, store):
    old = [6, 161, 161, 161, 8, 8, 183, *newest_first(40)]
    read_all(intake, old)
    sales = [154, 54, 90, 91, *[161] * 8, *old]
    for offset in (0, 5, 8):
        result = intake.add(page(sales, offset), at(5))
    assert result.status == "reached" and numbers(store)[:20] == sales[:20]


def test_one_misread_name_makes_no_duplicates(intake, store):
    sales = newest_first(40)
    intake.add(page(sales), at(0))
    shown = page(newest_first(41))
    wrong = replace(shown.rows[4], name=shown.rows[4].name.replace("R", "P", 1))
    result = intake.add(replace(shown, rows=(*shown.rows[:4], wrong, *shown.rows[5:])), at(5))
    assert result.new_count == 1 and numbers(store) == newest_first(41, 30)


def test_one_misread_price_makes_no_duplicates(intake, store):
    intake.add(page(newest_first(40)), at(0))
    shown = page(newest_first(40))
    wrong = replace(shown.rows[4], price=Price(Decimal(99), "Chaos Orb"))
    result = intake.add(replace(shown, rows=(*shown.rows[:4], wrong, *shown.rows[5:])), at(5))
    assert result.status == "ambiguous" and len(store.data.sales) == 11


def test_short_list(intake, store):
    assert intake.add(page([2, 1]), at(0)).status == "end"
    result = intake.add(page([3, 2, 1]), at(1))
    assert (result.status, result.new_count) == ("reached", 1) and numbers(store) == [3, 2, 1]


def test_start_again(intake, store):
    intake.add(page(newest_first(40)), at(0))
    intake.start_again(at(1))
    result = intake.add(page(newest_first(80)), at(2))
    assert "Starting point" in result.message
    assert all(s.baseline for s in store.data.sales) and len(store.data.sales) == 22
    later = intake.add(page(newest_first(82)), at(3))
    assert (later.status, later.new_count) == ("reached", 2)
