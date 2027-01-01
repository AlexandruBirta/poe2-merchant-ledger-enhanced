"""What the home page says: the next step, and what was sold from which group."""

from dataclasses import dataclass
from decimal import Decimal

from ledger.matching import HOVER
from ledger.prices import incomplete_tabs
from ledger.store import Data


@dataclass(frozen=True)
class Step:
    title: str
    text: str
    done: bool = False


def setup_steps(data: Data, keys: dict[str, str]) -> list[Step]:
    """Needed once, at the very beginning."""
    recorded = any(t.complete and not t.skipped for t in data.tabs)
    return [
        Step(
            "Set the starting point",
            f"In the game, open Sales History, scroll to the top and press {keys['check']}. "
            "Everything listed now counts as old.",
            bool(data.sales),
        ),
        Step(
            "Record your tabs",
            "Name your merchant tabs Solo 1, Solo 2, Guild 1 and so on. Open one and press "
            f"{keys['record_all']}: every item turns red. Point at each red item and press Ctrl+C until all are green.",
            recorded,
        ),
    ]


def next_step(data: Data, keys: dict[str, str]) -> Step:
    """The one thing that helps most right now."""
    missing, hovers = incomplete_tabs(data), open_hovers(data)
    first = next((step for step in setup_steps(data, keys) if not step.done), None)
    if data.round and missing:
        key = keys["record_all" if data.round.mode == "all" else "record_tab"]
        return Step("Finish recording", f"Still to do: {_names(missing)}. Open the tab in the game and press {key}.")
    if first:
        return first
    if hovers:
        return Step(
            f"{_count(hovers, 'sale')} {'needs' if hovers == 1 else 'need'} a closer look",
            f"Open Sales History and press {keys['check']}. Then point at a row marked HOVER and press "
            f"{keys['check']} again.",
        )
    if missing:
        return Step(
            f"Record {_count(len(missing), 'tab')}",
            f"Not complete: {_names(missing)}. Open it in the game, press {keys['record_tab']} and copy each red item.",
        )
    return Step(
        "You are all set",
        f"When something has sold, open Sales History and press {keys['check']}. "
        f"After adding or repricing items, press {keys['check']} in that tab and copy them.",
    )


def open_hovers(data: Data) -> int:
    return sum(s.label == HOVER and not s.baseline for s in data.sales)


def earnings(data: Data) -> dict[str | None, dict[str, Decimal]]:
    """What sales in the history brought in, for each group. None: new sales whose tab is not known yet."""
    result: dict[str | None, dict[str, Decimal]] = {"SOLO": {}, "GUILD": {}, None: {}}
    for sale in data.sales:
        if sale.price and (sale.group or not sale.baseline):
            part = result[sale.group]
            part[sale.price.currency] = part.get(sale.price.currency, Decimal(0)) + sale.price.amount
    return result


def _names(tabs: list[str]) -> str:
    more = f" and {len(tabs) - 5} more" if len(tabs) > 5 else ""
    return ", ".join(tabs[:5]) + more


def _count(number: int, word: str) -> str:
    return f"{number} {word}" if number == 1 else f"{number} {word}s"
