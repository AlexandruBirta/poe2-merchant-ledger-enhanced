"""Which tab did a sale come from? A wrong label is worse than HOVER or UNKNOWN."""

from dataclasses import dataclass
from datetime import datetime

from ledger.history import Popup, stats_agree
from ledger.items import canonical
from ledger.store import Sale, Store, StoredItem

HOVER, UNKNOWN = "HOVER", "UNKNOWN"
BOTH = "Equal items in solo and guild tabs"


@dataclass(frozen=True)
class Result:
    label: str
    group: str | None
    item_id: int | None
    reason: str
    confirmed: bool = False
    final: bool = False


def match_sales(sales: list[Sale], items: list[StoredItem]) -> dict[int, Result]:
    """Labels from name and price, for every sale that is not settled yet."""
    open_sales = [s for s in sales if not s.final and not s.confirmed]
    tied = {s.item_id for s in open_sales}
    free = [i for i in items if i.item and (i.state in ("present", "gone") or (i.state == "sold" and i.id in tied))]
    used: set[int] = set()
    return {sale.id: _decide(sale, open_sales, free, used) for sale in open_sales}


def match_popup(sale: Sale, popup: Popup, items: list[StoredItem], sales: list[Sale] = ()) -> Result:
    """Label from the stats in the hover popup, which must all agree."""
    proven = {s.item_id for s in sales if s.confirmed and s is not sale}
    agree = [
        i
        for i in items
        if i.item
        and i.state in ("present", "gone", "sold", "not_sold")
        and i.id not in proven
        and i.recorded_at <= sale.first_seen
        and canonical(i.item.name) == canonical(popup.name)
        and stats_agree(i.item.stats, popup)
    ]
    agree = [i for i in agree if i.state != "not_sold"] or agree  # put aside, perhaps because of a misread popup
    agree = [i for i in agree if i.item.price == sale.price] or agree
    if not agree:
        return Result(UNKNOWN, None, None, "No recorded item has these stats", final=True)
    if len({i.tab_id for i in agree}) == 1:
        best = min(agree, key=lambda i: (i.id != sale.item_id, i.state == "sold", i.state != "gone", i.id))
        return Result(best.tab_name, best.group, best.id, "All stats agree", True)
    groups = {i.group for i in agree}
    if len(groups) == 1:
        group = groups.pop()
        return Result(group, group, None, "Equal items in several tabs of this group", True)
    return Result(UNKNOWN, None, None, BOTH, final=True)


def apply(store: Store, results: dict[int, Result]) -> None:
    """Write the labels and mark paired items as sold."""
    items = {i.id: i for i in store.data.items}
    changed = [(s, results[s.id]) for s in store.data.sales if s.id in results]
    for sale, result in changed:
        if sale.item_id is not None and sale.item_id != result.item_id:
            _release(store, items.get(sale.item_id))
    for sale, result in changed:
        if result.item_id is not None:
            for other in store.data.sales:
                if other is not sale and other.item_id == result.item_id and other.id not in results:
                    other.label, other.group, other.item_id, other.final = HOVER, None, None, False
                    other.reason = "Its item belongs to another sale"
            items[result.item_id].state = "sold"
        sale.label, sale.group, sale.item_id = result.label, result.group, result.item_id
        sale.reason, sale.confirmed, sale.final = result.reason, result.confirmed, result.final
    store.save()


def finish_check(store: Store, started_at: datetime, reached: bool) -> None:
    """All new sales were read: tab labels are final, and items missing before it without a sale were not sold."""
    for sale in store.data.sales:
        if sale.label not in (HOVER, UNKNOWN):
            sale.final = True
    if reached:
        # Also rows whose stats fit several items: which of them was sold stays open.
        open_rows = [s for s in store.data.sales if s.item_id is None and (s.label != UNKNOWN or s.reason == BOTH)]
        for item in store.data.items:
            if item.state == "gone" and item.gone_at < started_at and not any(_named(s, item) for s in open_rows):
                item.state = "not_sold"
    store.save()


def _decide(sale: Sale, open_sales: list[Sale], free: list[StoredItem], used: set[int]) -> Result:
    named = [i for i in free if i.recorded_at <= sale.first_seen and _named(sale, i)]
    if not named:
        return Result(UNKNOWN, None, None, "No item of this name was recorded before the sale")
    if sale.baseline:
        return Result(HOVER, None, None, "Sold before the first check, maybe before recording began")
    if sale.price is None:
        return Result(HOVER, None, None, "The price in the list could not be read")
    if any(i.item.price is None for i in named):
        return Result(HOVER, None, None, "An item of this name was recorded without a price")
    fitting = [i for i in named if i.item.price == sale.price]
    if not fitting:
        return Result(HOVER, None, None, "Recorded with another price")
    if len({i.tab_id for i in fitting}) > 1:
        return Result(HOVER, None, None, "Items of this name and price are in several tabs")
    rivals = [s for s in open_sales if not s.baseline and s.price in (sale.price, None) and _same_name(s, sale)]
    left = sorted((i for i in fitting if i.id not in used), key=lambda i: (i.state == "present", i.id))
    if len(rivals) > len(fitting) or not left:
        return Result(HOVER, None, None, "More sales than recorded items")
    used.add(left[0].id)
    return Result(left[0].tab_name, left[0].group, left[0].id, "Name and price fit only this tab")


def _release(store: Store, item: StoredItem | None) -> None:
    """The pairing was wrong. The next look at the tab shows whether the item is still there."""
    if item is None or item.state != "sold":
        return
    taken = any(
        other.state == "present"
        and other.tab_id == item.tab_id
        and item.col < other.col + other.w
        and other.col < item.col + item.w
        and item.row < other.row + other.h
        and other.row < item.row + item.h
        for other in store.data.items
    )
    item.state = "gone" if item.gone_at or taken else "present"
    if taken and item.gone_at is None:
        item.gone_at = item.last_seen


def _named(sale: Sale, item: StoredItem) -> bool:
    name = canonical(item.item.name) if item.item else ""
    return name.startswith(canonical(sale.name)) if sale.maybe_cut else name == canonical(sale.name)


def _same_name(a: Sale, b: Sale) -> bool:
    return canonical(a.name) == canonical(b.name)
