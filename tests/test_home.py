from decimal import Decimal

import pytest
from helpers import at, item

from ledger.home import earnings, next_step, open_hovers, setup_steps
from ledger.items import Price
from ledger.settings import DEFAULT_KEYS
from ledger.store import Round, Sale, Store, StoredItem, Tab


@pytest.fixture
def data(tmp_path):
    return Store(tmp_path / "data.json").data


def tab(data, name="Solo 1", complete=True):
    data.tabs.append(Tab(len(data.tabs) + 1, name, name.split()[0].upper(), at(0), complete, False, at(0)))


def sale(data, label="Solo 1", group="SOLO", price="10 chaos", baseline=False, confirmed=False):
    amount, currency = price.split()
    worth = Price(Decimal(amount), f"{currency.title()} Orb")
    data.sales.append(
        Sale(
            50 + len(data.sales), "Ring", False, worth, baseline, False, at(1), label, group, None, "", confirmed, False
        )
    )


def set_up(data):
    tab(data)
    sale(data, "UNKNOWN", None, baseline=True)


def test_steps_follow_the_guide(data):
    assert [s.done for s in setup_steps(data, DEFAULT_KEYS)] == [False, False]
    assert (
        "Sales History" in setup_steps(data, DEFAULT_KEYS)[0].text and "F7" in setup_steps(data, DEFAULT_KEYS)[0].text
    )
    sale(data, baseline=True)
    assert [s.done for s in setup_steps(data, DEFAULT_KEYS)] == [True, False]
    tab(data)
    assert all(s.done for s in setup_steps(data, DEFAULT_KEYS))


def test_keys_in_texts_are_the_chosen_ones(data):
    keys = DEFAULT_KEYS | {"check": "Ctrl+K", "record_all": "F4"}
    text = " ".join(s.text for s in setup_steps(data, keys)) + next_step(data, keys).text
    assert "Ctrl+K" in text and "F4" in text and "F7" not in text and "F10" not in text


def test_next_step_first_start(data):
    assert next_step(data, DEFAULT_KEYS).title == "Set the starting point"


def test_next_step_record(data):
    sale(data, baseline=True)
    assert next_step(data, DEFAULT_KEYS).title == "Record your tabs"


def test_next_step_running_round_names_what_is_left(data):
    set_up(data)
    tab(data, "Solo 2", complete=False)
    data.round = Round("all", at(0))
    step = next_step(data, DEFAULT_KEYS)
    assert step.title == "Finish recording" and "Solo 2" in step.text and "F10" in step.text


def test_next_step_running_single_tab(data):
    set_up(data)
    tab(data, "Solo 2", complete=False)
    data.round = Round("current", at(0))
    assert "F8" in next_step(data, DEFAULT_KEYS).text


def test_next_step_hover(data):
    set_up(data)
    sale(data, "HOVER", None), sale(data, "HOVER", None), sale(data, "HOVER", None, baseline=True)
    step = next_step(data, DEFAULT_KEYS)
    assert step.title == "2 sales need a closer look" and "F7" in step.text
    assert open_hovers(data) == 2


def test_next_step_incomplete_tab(data):
    set_up(data)
    tab(data, "Solo 2", complete=False)
    step = next_step(data, DEFAULT_KEYS)
    assert step.title == "Record 1 tab" and "Solo 2" in step.text


def test_next_step_all_done(data):
    set_up(data)
    step = next_step(data, DEFAULT_KEYS)
    assert step.title == "You are all set" and "press F7 in that tab" in step.text and "F8" not in step.text


def test_earnings_by_group(data):
    sale(data, price="10 chaos"), sale(data, price="5 chaos"), sale(data, "Guild 3", "GUILD", "2 divine")
    sale(data, "GUILD", "GUILD", "1 divine", confirmed=True), sale(data, "HOVER", None, "7 exalted")
    sale(data, "Solo 1", "SOLO", "99 chaos", baseline=True, confirmed=True)
    sale(data, "UNKNOWN", None, "50 chaos", baseline=True)
    data.sales[0].price = None
    assert earnings(data) == {
        "SOLO": {"Chaos Orb": Decimal(104)},
        "GUILD": {"Divine Orb": Decimal(3)},
        None: {"Exalted Orb": Decimal(7)},
    }


def test_assumed_sales_are_not_earnings(data):
    tab(data)
    data.items.append(StoredItem(9, 1, "Solo 1", "SOLO", 0, 0, 1, 1, b"", item(), at(0), at(0), at(1), "gone"))
    assert earnings(data) == {"SOLO": {}, "GUILD": {}, None: {}}
