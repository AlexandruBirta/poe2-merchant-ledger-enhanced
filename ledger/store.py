"""The data file: everything the app remembers, in one local JSON file."""

import base64
import json
import os
import re
import shutil
from dataclasses import asdict, dataclass, field
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from ledger.items import Item, Price, parse_item

VERSION = 1
STATES = ("present", "gone", "sold", "not_sold")


class StoreError(Exception):
    """Neither the data file nor its backup can be read."""


@dataclass
class Tab:
    id: int
    name: str
    group: str  # GUILD or SOLO
    checked_at: datetime | None
    complete: bool
    skipped: bool
    recorded_at: datetime | None = None  # start of the last full recording that reached this tab


@dataclass
class StoredItem:
    id: int
    tab_id: int
    tab_name: str
    group: str
    col: int
    row: int
    w: int
    h: int
    icon: bytes
    item: Item | None  # None until it was copied once
    recorded_at: datetime | None
    last_seen: datetime
    gone_at: datetime | None
    state: str  # present, gone (assumed sold), sold (confirmed) or not_sold
    new_here: bool = False  # recorded where another or no item was known, so it may have been moved from elsewhere


@dataclass
class Sale:
    id: int
    name: str
    maybe_cut: bool
    price: Price | None  # None if it could not be read
    baseline: bool  # was already listed at the first check
    gap_below: bool  # older sales below this one were never read
    first_seen: datetime
    label: str
    group: str | None
    item_id: int | None
    reason: str
    confirmed: bool
    final: bool


@dataclass
class Round:
    mode: str  # current or all
    started_at: datetime


@dataclass
class Data:
    tabs: list[Tab] = field(default_factory=list)
    items: list[StoredItem] = field(default_factory=list)
    sales: list[Sale] = field(default_factory=list)  # newest first
    round: Round | None = None


class Store:
    def __init__(self, path: Path):
        self.path = path
        self._backup = path.with_name(path.name + ".bak")
        self._file_is_good = True
        self.damaged: Path | None = None  # where the unreadable file was put, if the older copy had to be used
        self.data = self._load()

    def next_id(self) -> int:
        everything = (*self.data.tabs, *self.data.items, *self.data.sales)
        return max((entry.id for entry in everything), default=0) + 1

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        new = self.path.with_name(self.path.name + ".tmp")
        with new.open("w", encoding="utf-8") as file:
            json.dump(_to_json(self.data), file, ensure_ascii=False)
            file.flush()
            os.fsync(file.fileno())
        if self.path.exists() and self._file_is_good:
            shutil.copyfile(self.path, self._backup)
        os.replace(new, self.path)
        self._file_is_good = True

    def archive(self, now: datetime) -> Path:
        """Put the data of a finished league aside and start empty."""
        self.save()
        old = _unused(self.path.with_name(f"data-{now:%Y-%m-%d}.json"))
        shutil.copyfile(self.path, old)
        self.data = Data()
        self.save()
        return old

    def _load(self) -> Data:
        if not self.path.exists() and not self._backup.exists():
            return Data()
        for path in (self.path, self._backup):
            try:
                data = _from_json(json.loads(path.read_text("utf-8")))
            except (OSError, ValueError, KeyError, TypeError, AttributeError, ArithmeticError, RecursionError):
                self._file_is_good = False
                continue
            if path == self._backup and self.path.exists():
                self.damaged = _unused(self.path.with_name("data-damaged.json"))
                shutil.copyfile(self.path, self.damaged)
            return data
        raise StoreError(f"The data file and its copy are damaged:\n{self.path}\n{self._backup}")


def _unused(path: Path) -> Path:
    number, free = 1, path
    while free.exists():
        number += 1
        free = path.with_name(f"{path.stem}-{number}{path.suffix}")
    return free


def _to_json(data: Data) -> dict:
    items = []
    for entry in data.items:
        fields = {key: value for key, value in vars(entry).items() if key not in ("item", "icon")}
        raw = entry.item.raw if entry.item else None
        items.append(_plain(fields) | {"item": raw, "icon": base64.b64encode(entry.icon).decode()})
    return {
        "version": VERSION,
        "tabs": [_plain(asdict(t)) for t in data.tabs],
        "items": items,
        "sales": [_plain(asdict(s)) for s in data.sales],
        "round": _plain(asdict(data.round)) if data.round else None,
    }


def _plain(value):
    if isinstance(value, dict):
        return {key: _plain(part) for key, part in value.items()}
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value) if isinstance(value, Decimal) else value


def _from_json(raw: dict) -> Data:
    if raw["version"] != VERSION:
        raise ValueError("unknown version")
    if not all(re.fullmatch(r"(Solo|Guild) [1-9]\d{0,3}", t["name"]) for t in raw["tabs"]):
        raise ValueError("unknown tab name")
    if not all(i["state"] in STATES for i in raw["items"]):
        raise ValueError("unknown state")
    return Data(
        tabs=[Tab(**_times(t, "checked_at", "recorded_at")) for t in raw["tabs"]],
        items=[
            StoredItem(
                **_times(i, "recorded_at", "last_seen", "gone_at")
                | {"icon": base64.b64decode(i["icon"]), "item": parse_item(i["item"]) if i["item"] else None}
            )
            for i in raw["items"]
        ],
        sales=[Sale(**_times(s, "first_seen") | {"price": _price(s["price"])}) for s in raw["sales"]],
        round=Round(**_times(raw["round"], "started_at")) if raw["round"] else None,
    )


def _price(raw: dict | None) -> Price | None:
    if raw and not Decimal(raw["amount"]).is_finite():
        raise ValueError("unknown amount")
    return raw and Price(Decimal(raw["amount"]), raw["currency"])


def _times(raw: dict, *keys: str) -> dict:
    return raw | {key: datetime.fromisoformat(raw[key]) if raw[key] else None for key in keys}
