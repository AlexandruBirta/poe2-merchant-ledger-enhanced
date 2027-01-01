"""What the guild tabs earned since the last payout. Paying out only marks the sales, nothing is sent anywhere."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from ledger.prices import amounts_words, price_words, tab_order
from ledger.store import Data, Sale

Amounts = dict[str, Decimal]  # per currency, never converted


@dataclass(frozen=True)
class Payout:
    sales: tuple[Sale, ...]
    tabs: dict[str, tuple[int, Amounts]]  # number of sales and what they brought in
    total: Amounts
    notes: tuple[str, ...]  # why the total may not be all


@dataclass(frozen=True)
class PastPayout:
    time: datetime
    count: int
    total: Amounts


def open_payout(data: Data) -> Payout:
    sales = tuple(s for s in data.sales if s.group == "GUILD" and s.paid_at is None and s.price)
    names = sorted({s.label for s in sales}, key=tab_order)
    tabs = {name: [s for s in sales if s.label == name] for name in names}
    return Payout(sales, {name: (len(part), _add(part)) for name, part in tabs.items()}, _add(sales), _notes(data))


def _notes(data: Data) -> tuple[str, ...]:
    last = max((s.paid_at for s in data.sales if s.paid_at), default=None)
    new = [s for s in data.sales if not s.baseline and (last is None or s.first_seen > last)]
    doubtful = [s for s in new if s.group is None and s.paid_at is None]
    priceless = [s for s in new if s.group == "GUILD" and s.paid_at is None and s.price is None]
    moved = [s for s in data.sales if s.paid_at and s.group != "GUILD"]
    notes = []
    if moved:
        words = f"{_count(len(moved), 'sale')} already paid out ({amounts_words(_add(moved))})"
        notes.append(f"Maybe paid too much: {words} no longer counted as guild. See the page Sales")
    if doubtful:
        notes.append(f"Not included: {_count(len(doubtful), 'new sale')} without a known tab. See the page Sales")
    if priceless:
        notes.append(f"Not included: {_count(len(priceless), 'guild sale')} whose price could not be read")
    if any(s.gap_below for s in new):
        notes.append("Some older sales were never read, so they are missing here")
    return tuple(notes)


def shares(total: Amounts, people: int) -> tuple[Amounts, Amounts]:
    """Whole orbs for each, and what is left over."""
    each = {currency: amount // people for currency, amount in total.items()}
    left = {currency: amount - each[currency] * people for currency, amount in total.items()}
    return {c: a for c, a in each.items() if a}, {c: a for c, a in left.items() if a}


def split_words(total: Amounts, people: int) -> tuple[str, str]:
    each, left = shares(total, people)
    words = f"{amounts_words(each)} each" if each else "nothing, less than one orb each"
    return words, amounts_words(left)


def report(payout: Payout, people: int, with_items: bool) -> str:
    """Plain text for a chat."""
    first, last = min(s.first_seen for s in payout.sales), max(s.first_seen for s in payout.sales)
    days = dict.fromkeys((_day(first), _day(last)))
    lines = [f"Guild sales, {' to '.join(days)}: {_count(len(payout.sales), 'sale')}"]
    lines += [f"{name}: {amounts_words(amounts)}" for name, (_, amounts) in payout.tabs.items()]
    lines.append(f"Total: {amounts_words(payout.total)}")
    if people > 1:
        each, left = split_words(payout.total, people)
        lines.append(f"Split between {people}: {each}")
        if left:
            lines.append(f"Left over: {left}")
    if with_items:
        lines += ["", *(f"- {s.name}: {price_words(s.price)} ({s.label})" for s in payout.sales)]
    return "\n".join(lines)


def pay(payout: Payout, now: datetime) -> None:
    """Only what was shown. A sale found in the meantime waits for the next payout."""
    for sale in payout.sales:
        sale.paid_at = now


def undo(data: Data) -> None:
    """Take back the last payout."""
    last = max((s.paid_at for s in data.sales if s.paid_at), default=None)
    for sale in data.sales:
        if sale.paid_at == last:
            sale.paid_at = None


def past_payouts(data: Data) -> list[PastPayout]:
    """Newest first. A label that changes later does not change what was paid."""
    times = sorted({s.paid_at for s in data.sales if s.paid_at}, reverse=True)
    parts = [(time, [s for s in data.sales if s.paid_at == time]) for time in times]
    return [PastPayout(time, len(part), _add(part)) for time, part in parts]


def _add(sales: Iterable[Sale]) -> Amounts:
    result: Amounts = {}
    for sale in sales:
        result[sale.price.currency] = result.get(sale.price.currency, Decimal(0)) + sale.price.amount
    return dict(sorted(result.items()))


def _day(time: datetime) -> str:
    time = time.astimezone()
    return f"{time.day} {time:%b %Y}"


def _count(number: int, word: str) -> str:
    return f"{number} {word}" if number == 1 else f"{number} {word}s"
