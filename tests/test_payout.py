from decimal import Decimal

from helpers import at

from ledger.items import Price
from ledger.payout import open_payout, past_payouts, pay, report, shares, undo
from ledger.store import Data, Sale


def sale(number, label="Guild 1", price="10 Chaos", minute=0, **more):
    amount, currency = price.split() if price else (None, None)
    group = {"Guild": "GUILD", "GUILD": "GUILD", "Solo": "SOLO"}.get(label.split()[0])
    worth = Price(Decimal(amount), f"{currency} Orb") if price else None
    entry = Sale(number, f"Ring {number}", False, worth, False, False, at(minute), label, group, None, "", False, True)
    for name, value in more.items():
        setattr(entry, name, value)
    return entry


def test_only_guild_money_that_was_not_paid_out():
    data = Data(sales=[
        sale(1), sale(2, "Guild 3", "5 Divine"), sale(3, "Solo 1"), sale(4, paid_at=at(1)),
        sale(5, "Guild 1", "3 Chaos"),
    ])  # fmt: skip
    found = open_payout(data)
    assert [s.id for s in found.sales] == [1, 2, 5]
    assert found.total == {"Chaos Orb": 13, "Divine Orb": 5}
    assert found.tabs == {"Guild 1": (2, {"Chaos Orb": 13}), "Guild 3": (1, {"Divine Orb": 5})}


def test_doubtful_sales_are_named_not_counted():
    data = Data(sales=[sale(1, "HOVER"), sale(2, "UNKNOWN"), sale(3, price=None), sale(4, "HOVER", baseline=True)])
    found = open_payout(data)
    assert found.total == {} and len(found.notes) == 2
    assert "2 new sales" in found.notes[0] and "1 guild sale" in found.notes[1]


def test_unknown_sales_from_before_the_last_payout_are_old_news():
    data = Data(sales=[sale(1, "UNKNOWN", minute=0), sale(2, paid_at=at(5))])
    assert open_payout(data).notes == ()


def test_missing_sales_are_told():
    assert "never read" in open_payout(Data(sales=[sale(1, gap_below=True)])).notes[0]


def test_whole_orbs_are_shared_and_the_rest_is_named():
    each, left = shares({"Chaos Orb": Decimal(10), "Divine Orb": Decimal(2)}, 3)
    assert each == {"Chaos Orb": 3} and left == {"Chaos Orb": 1, "Divine Orb": 2}


def test_pay_and_undo():
    data = Data(sales=[sale(1), sale(2, "Solo 1"), sale(3, price=None)])
    pay(open_payout(data), at(10))
    assert [s.paid_at for s in data.sales] == [at(10), None, None]  # without a price nothing was paid
    data.sales.insert(0, sale(4, price="2 Divine"))
    assert open_payout(data).total == {"Divine Orb": 2}
    pay(open_payout(data), at(20))
    assert [(p.time, p.count, p.total) for p in past_payouts(data)] == [
        (at(20), 1, {"Divine Orb": 2}), (at(10), 1, {"Chaos Orb": 10})]  # fmt: skip
    undo(data)
    assert open_payout(data).total == {"Divine Orb": 2} and len(past_payouts(data)) == 1


def test_past_payout_stays_when_a_label_changes_later():
    data = Data(sales=[sale(1)])
    pay(open_payout(data), at(10))
    data.sales[0].label, data.sales[0].group = "Solo 1", "SOLO"
    assert past_payouts(data)[0].total == {"Chaos Orb": 10}


def test_report_to_paste():
    data = Data(sales=[sale(2, "Guild 3", "5 Divine", 60), sale(1, minute=0)])
    assert report(open_payout(data), 1, False) == (
        "Guild sales, 1 Jan 2027: 2 sales\nGuild 1: 10 chaos\nGuild 3: 5 divine\nTotal: 10 chaos, 5 divine"
    )
    text = report(open_payout(data), 3, True)
    assert "Split between 3: 3 chaos, 1 divine each" in text and "Left over: 1 chaos, 2 divine" in text
    assert "- Ring 1: 10 chaos (Guild 1)" in text


def test_report_of_a_total_too_small_to_split():
    assert "Split between 20: nothing, less than one orb each" in report(open_payout(Data(sales=[sale(1)])), 20, False)


def test_a_paid_sale_that_loses_its_guild_label_is_told():
    """Otherwise the guild could be paid twice for one item."""
    for label in ("HOVER", "Solo 1"):
        notes = open_payout(Data(sales=[sale(2, minute=9), sale(1, label, paid_at=at(5))])).notes
        assert len(notes) == 1 and "1 sale" in notes[0] and "already paid out (10 chaos)" in notes[0]


def test_notes_are_only_about_sales_since_the_last_payout():
    old = [sale(1, "HOVER"), sale(2, price=None), sale(3, gap_below=True, paid_at=at(5))]
    assert open_payout(Data(sales=old)).notes == ()
    new = [sale(4, "HOVER", minute=9), sale(5, price=None, minute=9), sale(6, gap_below=True, minute=9)]
    assert len(open_payout(Data(sales=new + old)).notes) == 3


def test_a_gap_below_the_starting_point_is_no_news():
    assert open_payout(Data(sales=[sale(1, gap_below=True, baseline=True)])).notes == ()


def test_two_people_share_and_one_keeps_all():
    found = open_payout(Data(sales=[sale(1, price="11 Chaos")]))
    assert "Split between 2: 5 chaos each\nLeft over: 1 chaos" in report(found, 2, False)
    assert "Split" not in report(found, 1, False)


def test_shares_always_add_up_to_the_total():
    """Nobody may get an orb that was not earned, and none may disappear."""
    for amount in [*range(1, 60), Decimal("7.5")]:
        for people in range(1, 12):
            each, left = shares({"Chaos Orb": Decimal(amount)}, people)
            rest = left.get("Chaos Orb", 0)
            assert each.get("Chaos Orb", 0) * people + rest == amount and 0 <= rest < people
