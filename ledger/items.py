"""Copied item text to plain data."""

import re
from dataclasses import dataclass
from decimal import Decimal
from functools import cache

CURRENCIES = {"chaos": "Chaos Orb", "exalted": "Exalted Orb", "divine": "Divine Orb"}

_RANGE = re.compile(r"(\d+(?:\.\d+)?)\(-?\d+(?:\.\d+)?(?:-{1,2}\d+(?:\.\d+)?)?\)")
_TAG = re.compile(r" \((?:implicit|enchant|rune|added rune|crafted|desecrated|fractured)\)$")
_OPTIONS = re.compile(r"(?<=[A-Za-z])\([^)]*\)$")
_UNSCALABLE = re.compile(r"\s*\u2014 Unscalable Value")
_PRICE = re.compile(r"Note: ~b/o (\d+(?:\.\d+)?) (\w+)")
_CANONICAL = str.maketrans({"I": "1", "L": "1", "|": "1", "O": "0"})


class ItemTextError(ValueError):
    """The text is not a complete PoE2 item."""


@dataclass(frozen=True)
class Price:
    amount: Decimal
    currency: str


@dataclass(frozen=True)
class Item:
    item_class: str
    rarity: str
    name: str
    item_level: int | None
    stats: tuple[str, ...]
    price: Price | None
    raw: str


@cache
def canonical(text: str) -> str:
    """Text reduced to what the screen reader cannot confuse."""
    return re.sub(r"[^A-Z0-9%+.\-]", "", text.upper().translate(_CANONICAL))


def parse_item(text: str) -> Item:
    raw = "\n".join(line.strip() for line in text.strip().splitlines())
    sections = [s.strip().split("\n") for s in re.split(r"^-{8}$", raw, flags=re.M)]
    head = sections[0]
    if len(sections) < 2 or not head[0].startswith("Item Class: "):
        raise ItemTextError("This is not a PoE2 item")
    rarity_at = next((n for n, line in enumerate(head) if line.startswith("Rarity: ")), None)
    if rarity_at is None or len(head) <= rarity_at + 1:
        raise ItemTextError("This is not a complete PoE2 item")
    rarity = head[rarity_at].removeprefix("Rarity: ")
    lines = raw.split("\n")
    has_headings = any(line.startswith("{") for line in lines)
    if rarity in ("Magic", "Rare", "Unique") and not has_headings and "Unidentified" not in lines:
        raise ItemTextError("The modifier details are missing from the copied text")
    level = next((re.match(r"Item Level: (\d+)", line) for line in lines if line.startswith("Item Level: ")), None)
    price = next((_price(line) for line in lines if line.startswith("Note:")), None)
    return Item(
        item_class=head[0].removeprefix("Item Class: "),
        rarity=rarity,
        name=" ".join(head[rarity_at + 1 : rarity_at + 3]),
        item_level=int(level.group(1)) if level else None,
        stats=tuple(s for section in sections[1:] for s in _stats(section)),
        price=price,
        raw=raw,
    )


def same_item(a: Item, b: Item) -> bool:
    """Equal apart from the price."""
    return _without_note(a.raw) == _without_note(b.raw)


def _stats(section: list[str]) -> list[str]:
    stats, below_heading = [], False
    for line in section:
        if line.startswith("{"):
            below_heading = True
        elif line and (below_heading or _TAG.search(line)):
            line = _TAG.sub("", _UNSCALABLE.sub("", line))
            stats.append(_OPTIONS.sub("", _RANGE.sub(r"\1", line)).strip())
    return stats


def _price(line: str) -> Price | None:
    match = _PRICE.fullmatch(line)
    if not match or match.group(2) not in CURRENCIES:
        return None
    return Price(Decimal(match.group(1)), CURRENCIES[match.group(2)])


def _without_note(raw: str) -> str:
    return "\n".join(line for line in raw.split("\n") if not line.startswith("Note:")).rstrip("-\n")
