from decimal import Decimal

import pytest
from helpers import at, item

from ledger.items import Price
from ledger.prices import incomplete_tabs, price_list, sums
from ledger.store import Round, Sale, Store, StoredItem, Tab


@pytest.fixture
def data(tmp_path):
    return Store(tmp_path / "data.json").data


def add(data, tab, price="10 chaos", state="present", col=0, row=0, name="Glyph Scar Sapphire"):
    known = next((t for t in data.tabs if t.name == tab), None)
    if known is None:
        known = Tab(len(data.tabs) + 1, tab, tab.split()[0].upper(), at(0), True, False)
        data.tabs.append(known)
    entry = StoredItem(
        100 + len(data.items), known.id, tab, known.group, col, row, 1, 1, b"", item(name, price), at(0), at(1),
        None if state in ("present", "sold") else at(5), state)  # fmt: skip
    data.items.append(entry)
    return entry


def test_lines_sorted_by_tab_then_slot(data):
    add(data, "Guild 1"), add(data, "Solo 10"), add(data, "Solo 2", row=1), add(data, "Solo 2", col=3)
    assert [(x.tab, x.place) for x in price_list(data)] == [
        ("Solo 2", "row 1, column 4"), ("Solo 2", "row 2, column 1"),
        ("Solo 10", "row 1, column 1"), ("Guild 1", "row 1, column 1")]  # fmt: skip


def test_statuses(data):
    for col, state in enumerate(("present", "gone", "sold", "not_sold")):
        add(data, "Solo 1", state=state, col=col)
    assert [x.status for x in price_list(data)] == ["in tab", "sold?", "sold", "not sold"]
    assert price_list(data)[1].seen == at(5)


def test_sold_uses_history_price(data):
    sold = add(data, "Solo 1", state="sold")
    price = Price(Decimal(8), "Chaos Orb")
    data.sales.append(
        Sale(1, "x", False, price, False, False, at(2), "Solo 1", "SOLO", sold.id, "", False, True)
    )  # fmt: skip
    assert price_list(data)[0].price == price


def test_sums_keep_currencies_and_status_apart(data):
    add(data, "Solo 1"), add(data, "Solo 2", "2.5 chaos"), add(data, "Solo 1", "1 divine", col=1)
    add(data, "Solo 1", state="gone", col=2), add(data, "Guild 1")
    assert sums(price_list(data)) == {
        ("SOLO", "in tab"): {"Chaos Orb": Decimal("12.5"), "Divine Orb": Decimal(1)},
        ("SOLO", "sold?"): {"Chaos Orb": Decimal(10)},
        ("GUILD", "in tab"): {"Chaos Orb": Decimal(10)},
    }


def test_item_without_price_is_listed_not_summed(data):
    add(data, "Solo 1", None)
    assert price_list(data)[0].price is None and sums(price_list(data)) == {}


def test_incomplete_tabs(data):
    add(data, "Solo 1"), add(data, "Solo 3")
    data.tabs[1].complete = False
    assert incomplete_tabs(data) == ["Solo 2", "Solo 3"]
    data.tabs.append(Tab(9, "Solo 2", "SOLO", None, False, True))
    assert incomplete_tabs(data) == ["Solo 3"]


def test_unfinished_round_makes_tabs_incomplete(data):
    add(data, "Solo 1"), add(data, "Solo 2")
    data.tabs[0].recorded_at = at(10)
    data.round = Round("all", at(10))
    assert incomplete_tabs(data) == ["Solo 2"]
