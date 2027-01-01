"""All recorded items with their prices, and sums per currency. Currencies are never converted."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from ledger.flow import GROUPS, all_names
from ledger.items import Price
from ledger.store import Data

STATUS = {"present": "in tab", "gone": "sold?", "sold": "sold", "not_sold": "not sold"}


@dataclass(frozen=True)
class PriceLine:
    item_id: int
    tab: str
    group: str
    place: str
    name: str
    price: Price | None
    status: str
    seen: datetime
    listed: datetime | None


def price_list(data: Data) -> list[PriceLine]:
    """Sorted by tab and slot. A sold item has the price it really sold for."""
    sold_for = {s.item_id: s.price for s in data.sales if s.item_id is not None and s.price}
    items = sorted((i for i in data.items if i.item), key=lambda i: (tab_order(i.tab_name), i.row, i.col, i.id))
    return [
        PriceLine(
            i.id,
            i.tab_name,
            i.group,
            f"row {i.row + 1}, column {i.col + 1}",
            i.item.name,
            sold_for.get(i.id, i.item.price) if i.state == "sold" else i.item.price,
            STATUS[i.state],
            i.gone_at or i.last_seen,
            i.listed_at,
        )
        for i in items
    ]


def sums(lines: list[PriceLine]) -> dict[tuple[str, str], dict[str, Decimal]]:
    """Amount per currency, for each group and status."""
    result: dict[tuple[str, str], dict[str, Decimal]] = {}
    for line in lines:
        if line.price:
            part = result.setdefault((line.group, line.status), {})
            part[line.price.currency] = part.get(line.price.currency, Decimal(0)) + line.price.amount
    return result


def incomplete_tabs(data: Data) -> list[str]:
    """Tabs whose prices are missing or from before the running recording."""
    tabs = {t.name: t for t in data.tabs}
    return [
        name for name in all_names({t.name for t in data.tabs if not t.skipped}) if not _is_known(data, tabs.get(name))
    ]


def _is_known(data: Data, tab) -> bool:
    if tab is None:
        return False
    old = (
        data.round is not None
        and data.round.mode == "all"
        and (tab.recorded_at is None or tab.recorded_at < data.round.started_at)
    )
    return tab.skipped or (tab.complete and not old)


def tab_order(name: str) -> tuple[int, int]:
    """Solo 2 before Solo 10 before Guild 1. Only GUILD, without a number, comes last."""
    word, _, number = name.partition(" ")
    return GROUPS.index(word.title()), int(number or 10_000)


def price_words(price: Price | None) -> str:
    if price is None:
        return "no price"
    return f"{price.amount.normalize():f} {currency_word(price.currency)}"


def currency_word(currency: str) -> str:
    return currency.removesuffix(" Orb").lower()


def amounts_words(amounts: dict[str, Decimal], between: str = ", ") -> str:
    return between.join(price_words(Price(amount, currency)) for currency, amount in amounts.items())
