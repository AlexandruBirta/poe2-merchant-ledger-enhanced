from dataclasses import replace
from decimal import Decimal

import pytest
from helpers import at, cell, item, reading

from ledger.history import Popup
from ledger.items import Price
from ledger.matching import HOVER, apply, finish_check, match_popup, match_sales
from ledger.recording import Recorder
from ledger.store import Round, Sale, Store, StoredItem

NAME = "Glyph Scar Sapphire"
TABS = {"G1": (1, "Guild 1", "GUILD"), "G3": (2, "Guild 3", "GUILD"), "S5": (3, "Solo 5", "SOLO")}


class World:
    def __init__(self, path):
        self.store = Store(path)

    def item(self, tab, price="10 chaos", name=NAME, stat="12% increased Life", state="present", minute=0):
        number, tab_name, group = TABS[tab]
        entry = StoredItem(
            self.store.next_id(), number, tab_name, group, len(self.store.data.items), 0, 1, 1, b"",
            item(name, price, stat), at(minute), at(minute), None if state == "present" else at(minute),
            state)  # fmt: skip
        self.store.data.items.append(entry)
        return entry

    def sale(self, amount=10, currency="Chaos Orb", name=NAME, cut=False, baseline=False, minute=10):
        price = Price(Decimal(amount), currency)
        sale = Sale(
            self.store.next_id(), name, cut, price, baseline, False, at(minute),
            "UNKNOWN", None, None, "", False, False)  # fmt: skip
        self.store.data.sales.insert(0, sale)
        return sale

    def settle(self):
        apply(self.store, match_sales(self.store.data.sales, self.store.data.items))

    def hover(self, sale, stat="12% increased Life"):
        result = match_popup(sale, Popup(sale.name, (stat,), (stat,)), self.store.data.items)
        apply(self.store, {sale.id: result})
        return result


@pytest.fixture
def w(tmp_path):
    return World(tmp_path / "data.json")


@pytest.fixture
def labels(w):
    def check(*expected):
        """Labels of all sales, oldest first."""
        results = match_sales(w.store.data.sales, w.store.data.items)
        assert all(r.reason for r in results.values())
        assert tuple(results[s.id].label for s in reversed(w.store.data.sales)) == expected
        return results

    return check


def test_name_and_price(w, labels):
    w.item("G3")
    sale = w.sale()
    assert labels("Guild 3")[sale.id].group == "GUILD"


def test_gone_item_still_matches(w, labels):
    w.item("G3", state="gone")
    w.sale()
    labels("Guild 3")


def test_twins_in_one_tab(w, labels):
    w.item("G3"), w.item("G3", stat="9% increased Life")
    w.sale()
    labels("Guild 3")


def test_two_sales_two_twins(w, labels):
    w.item("G3"), w.item("G3", stat="9% increased Life")
    w.sale(), w.sale()
    assert len({r.item_id for r in labels("Guild 3", "Guild 3").values()}) == 2


def test_gone_twin_is_taken_first(w, labels):
    w.item("G3")
    gone = w.item("G3", stat="9% increased Life", state="gone")
    sale = w.sale()
    assert labels("Guild 3")[sale.id].item_id == gone.id


def test_more_sales_than_items(w, labels):
    w.item("G3")
    w.sale(), w.sale()
    labels("HOVER", "HOVER")


def test_twins_in_different_tabs(w, labels):
    w.item("G3"), w.item("S5")
    w.sale()
    labels("HOVER")


def test_twins_with_different_prices(w, labels):
    w.item("G3", "5 exalted"), w.item("S5", "1 divine")
    w.sale(1, "Divine Orb")
    labels("Solo 5")


def test_other_price(w, labels):
    w.item("G3", "4 chaos")
    w.sale(5)
    labels("HOVER")


def test_no_listing_price(w, labels):
    w.item("G3", None)
    w.sale()
    labels("HOVER")


def test_twin_without_price_blocks(w, labels):
    w.item("G3"), w.item("S5", None)
    w.sale()
    labels("HOVER")


def test_never_recorded(w, labels):
    w.item("G3", name="Doom Loop Ruby")
    w.sale()
    labels("UNKNOWN")


@pytest.mark.parametrize("state", ["sold", "not_sold"])
def test_used_up_item_is_no_candidate(w, labels, state):
    w.item("G3", state=state)
    w.sale()
    labels("UNKNOWN")


def test_baseline_with_candidate(w, labels):
    w.item("G3")
    w.sale(baseline=True)
    labels("HOVER")


def test_baseline_without_candidate(w, labels):
    w.sale(baseline=True)
    labels("UNKNOWN")


def test_older_row_changes_count(w):
    only = w.item("G3")
    w.sale()
    w.settle()
    assert only.state == "sold"
    w.sale()
    w.settle()
    assert [s.label for s in w.store.data.sales] == ["HOVER", "HOVER"] and only.state == "present"


def test_cut_name(w, labels):
    w.item("G3", name="Chernobog's Pillar Blacksteel Tower Shield")
    w.sale(name="Chernobog's Pillar Blacksteel Tower Shie", cut=True)
    labels("Guild 3")


def test_popup_one(w):
    w.item("G3"), w.item("S5", stat="9% increased Life")
    result = w.hover(w.sale())
    assert (result.label, result.confirmed) == ("Guild 3", True)


def test_popup_two_same_tab(w):
    w.item("G3"), w.item("G3")
    result = w.hover(w.sale())
    assert (result.label, result.confirmed) == ("Guild 3", True)


def test_popup_same_group(w):
    w.item("G1"), w.item("G3")
    result = w.hover(w.sale())
    assert (result.label, result.group) == ("GUILD", "GUILD")


def test_popup_both_groups(w):
    w.item("S5"), w.item("G3")
    assert w.hover(w.sale()).label == "UNKNOWN"


def test_popup_none(w):
    w.item("G3")
    assert w.hover(w.sale(), "99% increased Life").label == "UNKNOWN"


def test_disproved_label_does_not_come_back(w):
    wrong = w.item("G3")
    sale = w.sale()
    w.settle()
    w.hover(sale, "99% increased Life")
    w.settle()
    assert (sale.label, wrong.state) == ("UNKNOWN", "present")


def test_popup_unidentified(w, ee2_items):
    from ledger.items import parse_item

    boots = parse_item(next(t for t in ee2_items if "Dunerunner Sandals" in t))
    w.item("G3").item = boots
    w.item("S5").item = boots
    sale = w.sale(name="Dunerunner Sandals")
    assert match_popup(sale, Popup(sale.name, ("Unidentified",), ()), w.store.data.items).label == "UNKNOWN"


def test_popup_prefers_the_listed_price(w):
    w.item("G3", "10 chaos"), w.item("S5", "3 divine")
    assert w.hover(w.sale(10)).label == "Guild 3"


def test_popup_baseline(w):
    w.item("G3")
    result = w.hover(w.sale(baseline=True))
    assert (result.label, result.confirmed) == ("Guild 3", True)


def test_popup_corrects_label(w):
    wrong = w.item("G3", stat="9% increased Life")
    sale = w.sale()
    w.settle()
    right = w.item("S5", minute=5)
    assert sale.label == "Guild 3" and w.hover(sale).label == "Solo 5"
    assert (wrong.state, right.state) == ("present", "sold")


def test_popup_takes_the_item_from_an_unproven_row(w):
    first, second = w.item("G3"), w.item("G3", stat="9% increased Life")
    sales = [w.sale(), w.sale()]
    w.settle()
    holder = next(s for s in sales if s.item_id == second.id)
    other = next(s for s in sales if s.item_id == first.id)
    w.hover(other, "9% increased Life")
    assert (other.item_id, second.state) == (second.id, "sold")
    w.settle()
    assert (holder.label, holder.item_id) == ("Guild 3", first.id)


# apply and the whole cycle


def test_released_item_whose_place_is_taken_is_gone(w):
    old = w.item("G3")
    w.sale()
    w.settle()
    w.item("G3", name="Doom Loop Ruby").col = old.col
    w.sale()
    w.settle()
    assert old.state == "gone"


def test_paired_item_leaves_its_tab(w):
    sold = w.item("G3")
    sale = w.sale()
    w.settle()
    assert sold.state == "sold" and (sale.label, sale.group, sale.item_id) == ("Guild 3", "GUILD", sold.id)


def test_hover_or_unknown_changes_no_item(w):
    items = [w.item("G3"), w.item("S5")]
    w.sale(), w.sale(name="Doom Loop Ruby")
    w.settle()
    assert [i.state for i in items] == ["present", "present"]


def test_final_label_ignores_later_twin(w):
    w.item("G3")
    old = w.sale()
    w.settle()
    finish_check(w.store, at(10), True)
    w.item("S5", minute=20)
    new = w.sale(minute=30)
    w.settle()
    assert (old.label, new.label) == ("Guild 3", "Solo 5")


def test_item_recorded_after_the_sale_was_seen_is_no_candidate(w, labels):
    w.item("G3", minute=20)
    w.sale(minute=10)
    labels("UNKNOWN")


def test_hover_rows_stay_open_after_finish(w):
    w.item("G3"), w.item("S5")
    sale = w.sale()
    w.settle()
    finish_check(w.store, at(10), True)
    assert not sale.final


def test_confirmed_row_is_not_decided_again(w):
    w.item("G3"), w.item("S5", stat="9% increased Life")
    sale = w.sale()
    w.hover(sale)
    w.settle()
    assert sale.confirmed and sale.label == "Guild 3"


def test_assumed_sale_is_confirmed_by_history(w):
    gone = w.item("G3", state="gone")
    w.sale()
    w.settle()
    assert gone.state == "sold" and len(w.store.data.items) == 1


def test_complete_check_clears_item_taken_out(w):
    gone = w.item("G3", state="gone")
    finish_check(w.store, at(10), True)
    assert gone.state == "not_sold"


def test_end_of_list_keeps_it_assumed(w):
    gone = w.item("G3", state="gone")
    finish_check(w.store, at(10), False)
    assert gone.state == "gone"


def test_check_before_it_went_missing_proves_nothing(w):
    gone = w.item("G3", state="gone", minute=20)
    finish_check(w.store, at(10), True)
    assert gone.state == "gone"


@pytest.mark.parametrize("baseline", [True, False])
def test_open_hover_row_keeps_it_assumed(w, baseline):
    gone = w.item("G3", "3 divine", state="gone")
    w.sale(baseline=baseline)
    w.settle()
    finish_check(w.store, at(10), True)
    assert gone.state == "gone"


def test_record_sell_check(tmp_path):
    store = Store(tmp_path / "data.json")
    store.data.round = Round("current", at(0))
    recorder = Recorder(store)
    recorder.press(reading("Guild 3", cell(0), cell(1, shade=90)), at(0))
    recorder.copy(item(), (0, 0), True)
    recorder.copy(item("Bramble Shard Emerald"), (1, 0), True)
    w = World(tmp_path / "data.json")
    w.sale()
    w.settle()
    assert [i.item.name for i in w.store.data.items if i.state == "present"] == ["Bramble Shard Emerald"]
    w.store.save()
    assert Store(w.store.path).data == w.store.data


def test_record_over_then_check(w):
    old = w.item("G3", state="gone")
    w.item("G3", name="Doom Loop Ruby", minute=5)
    sale = w.sale()
    w.settle()
    assert sale.item_id == old.id


def test_sale_without_readable_price_needs_a_hover(w):
    thing = w.item("G1")
    sale = w.sale()
    sale.price = None
    w.settle()
    assert sale.label == "HOVER" and thing.state == "present"
    w.hover(sale)
    assert sale.label == "Guild 1" and thing.state == "sold"


def test_sale_without_readable_price_counts_as_rival(w):
    w.item("G1")
    first, second = w.sale(), w.sale(minute=11)
    second.price = None
    w.settle()
    assert first.label == "HOVER"


@pytest.mark.parametrize("other", ["G3", "S5"])
def test_item_sold_by_an_undecided_hover_is_not_marked_unsold(w, other):
    first, second = w.item("G1", minute=0), w.item(other, minute=0)
    sale = w.sale()
    w.hover(sale)
    second.state, second.gone_at = "gone", at(11)
    finish_check(w.store, at(20), True)
    assert second.state == "gone" and first.state == "present"


def test_second_hover_finds_an_item_marked_as_not_sold(w):
    """The first popup was misread, and then a complete check put the item aside."""
    right = w.item("G1", state="gone", minute=5)
    w.item("S5", stat="40% increased Life")
    sale = w.sale()
    assert w.hover(sale, "7% increased Life").label == "UNKNOWN"
    right.state = "not_sold"
    assert w.hover(sale).label == "Guild 1" and right.state == "sold"


def test_second_hover_prefers_an_item_that_is_not_put_aside(w):
    aside, here = w.item("G1", state="not_sold", minute=5), w.item("S5")
    assert w.hover(w.sale()).label == "Solo 5" and (aside.state, here.state) == ("not_sold", "sold")


def test_cut_name_read_without_its_dots(w, labels):
    w.item("G1", name="Cheetahs Greaves of Titanium Skin")
    w.sale(name="Cheetahs Greaves of Titanium", cut=True)
    labels("Guild 1")


# Small conditions that decide about a right or wrong label


def test_longer_name_is_another_item_unless_the_row_is_cut(w, labels):
    w.item("G1", name="Glyph Scar Sapphire Ring")
    w.sale(name="Glyph Scar Sapphire")
    labels("UNKNOWN")


def test_proven_item_is_not_given_to_a_second_hover(w):
    w.item("G1")
    first, second = w.sale(minute=10), w.sale(minute=11)
    assert w.hover(first).confirmed
    popup = Popup(second.name, ("12% increased Life",), ("12% increased Life",))
    assert match_popup(second, popup, w.store.data.items, w.store.data.sales).label == "UNKNOWN"
    assert match_popup(first, popup, w.store.data.items, w.store.data.sales).label == "Guild 1"  # again the same row


def test_old_sales_are_no_rivals(w, labels):
    w.item("G1")
    w.sale(baseline=True)
    w.sale()
    labels("HOVER", "Guild 1")


def test_sold_item_of_another_sale_is_no_candidate(w, labels):
    w.item("G1", state="sold")
    w.sale()
    labels("UNKNOWN")


def test_released_item_keeps_the_time_it_was_last_seen(w):
    """Without a time it could never be cleared as not sold."""
    wrong = w.item("G1", stat="1% increased Life")
    w.item("S5", price="99 chaos")
    sale = w.sale()
    w.settle()
    w.store.data.items.append(replace(wrong, id=90, state="present", item=item("Other Thing Ring")))
    assert wrong.state == "sold" and w.hover(sale).label == "Solo 5"
    assert wrong.state == "gone" and wrong.gone_at == wrong.last_seen


def test_released_item_returns_if_only_another_tab_uses_its_place(w):
    wrong = w.item("G1", stat="1% increased Life")
    other = w.item("S5", price="99 chaos")
    sale = w.sale()
    w.settle()
    w.store.data.items.append(
        replace(wrong, id=90, tab_id=other.tab_id, state="present", item=item("Other Thing Ring"))
    )
    w.hover(sale)
    assert wrong.state == "present" and wrong.gone_at is None


def sell_second_of_two(tmp_path, shade=90, first_stat="10% increased Life"):
    """Two items of the same name and price are recorded. The second sells, and Sales History is read first."""
    w = World(tmp_path / "data.json")
    rec = Recorder(w.store)
    w.store.data.round = Round("current", at(0))
    rec.press(reading("Guild 1", cell(0), cell(1, shade=shade)), at(0))
    rec.copy(item(stat=first_stat), (0, 0), True)
    rec.copy(item(stat="20% increased Life"), (1, 0), True)
    w.store.data.round = None
    sale = w.sale()
    w.settle()
    finish_check(w.store, at(10), True)
    return w, rec, sale


@pytest.mark.parametrize("shade", [10, 90])
def test_the_tab_shows_which_of_two_equal_offers_was_sold(tmp_path, shade):
    w, rec, sale = sell_second_of_two(tmp_path, shade)
    view = rec.press(reading("Guild 1", cell(0)), at(11))
    first, second = w.store.data.items
    assert (first.state, second.state, sale.item_id) == ("present", "sold", second.id)
    assert view.red == () and len(view.green) == 1  # nothing has to be copied again
    w.settle()
    finish_check(w.store, at(12), True)
    assert (first.state, second.state, sale.label) == ("present", "sold", "Guild 1")


def test_an_equal_offer_that_stayed_still_counts_for_the_next_sale(tmp_path):
    w, rec, _ = sell_second_of_two(tmp_path)
    rec.press(reading("Guild 1", cell(0)), at(11))
    finish_check(w.store, at(12), True)
    w.item("S5", stat="30% increased Life", minute=20)
    later = w.sale(minute=30)
    w.settle()
    assert later.label == HOVER


def test_a_proven_sale_is_not_given_to_another_item(tmp_path):
    w, rec, sale = sell_second_of_two(tmp_path)
    sale.confirmed = True
    rec.press(reading("Guild 1", cell(0)), at(11))
    assert sale.item_id == w.store.data.items[0].id


def test_both_equal_offers_still_there_changes_nothing(tmp_path):
    w, rec, sale = sell_second_of_two(tmp_path)
    rec.press(reading("Guild 1", cell(0), cell(1, shade=90)), at(11))
    assert sale.item_id == w.store.data.items[0].id


@pytest.mark.parametrize("checked_between", [True, False])
def test_new_item_in_the_sold_place_does_not_bring_the_old_one_back(tmp_path, checked_between):
    w, rec, sale = sell_second_of_two(tmp_path)
    first, second = w.store.data.items
    if checked_between:
        rec.press(reading("Guild 1", cell(1, shade=90)), at(11))
    new = rec.press(reading("Guild 1", cell(0), cell(1, shade=90)), at(12))
    assert len(new.red) == 1
    rec.press(reading("Guild 1", cell(0)), at(13))  # the second one was taken out
    assert (first.state, second.state, sale.item_id) == ("sold", "gone", first.id)
    here = [i for i in w.store.data.items if i.state == "present"]
    assert len(here) == 1


def test_item_recorded_at_the_moment_of_the_check_counts(w, labels):
    """One key press reads the tab and the list together."""
    w.item("G3", minute=10)
    w.sale(minute=10)
    labels("Guild 3")


def test_equal_items_in_tabs_of_one_group_are_settled_by_a_hover(w):
    w.item("G1"), w.item("G3")
    sale = w.sale()
    w.hover(sale)
    assert (sale.label, sale.group, sale.item_id, sale.confirmed) == ("GUILD", "GUILD", None, True)


@pytest.mark.parametrize("col,row,state", [(2, 3, "present"), (6, 3, "present"), (4, 1, "present"), (4, 6, "present"),
                                           (3, 3, "gone"), (5, 3, "gone"), (4, 2, "gone"), (4, 5, "gone")])  # fmt: skip
def test_released_item_looks_at_every_edge_of_its_place(w, col, row, state):
    """It is 2 wide and 3 high at column 4, row 3. Another item of 2 x 2 touches it or covers a part."""
    wrong, sale = w.item("G1", stat="1% increased Life"), w.sale()
    wrong.col, wrong.row, wrong.w, wrong.h = 4, 3, 2, 3
    w.settle()
    other = w.item("G1", name="Doom Loop Ruby")
    other.col, other.row, other.w, other.h = col, row, 2, 2
    w.hover(sale)  # other stats: this item was not sold
    assert wrong.state == state
