"""Keys, look and window places, stored in settings.json."""

import json
import os
import re
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from ledger.layout import Rect
from ledger.win import parse_keys

DEFAULT_KEYS = {"check": "F7", "record_tab": "F8", "record_all": "F10", "prices": "F11", "overlay": "F3"}
SIZES = (80, 90, 100, 110, 125, 150)  # of the text in the window, in percent
PRICES_SIZES = SIZES[:-1]  # the price list has no room for more beside the game
STYLES = ("border", "fill", "both")


@dataclass(frozen=True)
class Look:
    style: str
    colour: str
    opacity: int  # of the fill, in percent
    width: int  # of the border, in reference pixels
    tick: bool


RED = Look("both", "#E03131", 35, 3, False)
GREEN = Look("both", "#40C057", 35, 3, True)


@dataclass
class Settings:
    keys: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_KEYS))
    red: Look = RED
    green: Look = GREEN
    grid_lines: bool = True
    label_seconds: int = 15
    bar_scale: int = 100
    bar_width: int | None = None
    bar_position: tuple[int, int] | None = None
    prices_place: Rect | None = None
    monitors: str = ""
    remind_hours: int = 8  # 0: never
    people: int = 1  # who share the guild money
    window_size: int = 100
    prices_size: int = 100

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        new = path.with_name(path.name + ".tmp")
        new.write_text(json.dumps(asdict(self), indent=2), "utf-8")
        os.replace(new, path)

    def set_key(self, action: str, keys: str) -> None:
        """Two actions cannot share a key, so an action that has this one gets the old key of the other."""
        parse_keys(keys)
        for other, used in self.keys.items():
            if other != action and used.upper() == keys.upper():
                self.keys[other] = self.keys[action]
        self.keys[action] = keys

    def reset_keys(self) -> None:
        self.keys.update(DEFAULT_KEYS)

    def reset_look(self) -> None:
        self.red, self.green, self.grid_lines, self.label_seconds = RED, GREEN, True, 15

    def reset_places(self) -> None:
        self.bar_position = self.prices_place = self.bar_width = None
        self.bar_scale = 100

    def use_monitors(self, key: str) -> bool:
        """Forget window places if the monitors are not the ones they were chosen on."""
        changed = bool(self.monitors) and key != self.monitors
        self.monitors = key
        if changed:
            self.bar_position = self.prices_place = None
        return changed


def monitor_key(screens: list[tuple[Rect, float]], primary: Rect) -> str:
    places = sorted((r.x, r.y, r.w, r.h, scaling) for r, scaling in screens)
    return f"{places} primary {primary.x},{primary.y}"


def load(path: Path) -> Settings:
    """Saved settings. Whatever is missing or not valid gets its default."""
    settings = Settings()
    try:
        raw = json.loads(path.read_text("utf-8"))
        names = [f.name for f in fields(Settings) if f.name in raw]
    except (OSError, ValueError, TypeError, RecursionError):
        return settings
    for name in names:
        try:
            setattr(settings, name, _READ[name](raw[name]))
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
            continue
    return settings


def _keys(raw: dict) -> dict[str, str]:
    keys = {action: raw[action] for action in DEFAULT_KEYS}
    for text in keys.values():
        parse_keys(text)
    if len({k.upper() for k in keys.values()}) < len(keys):
        raise ValueError("a key is used twice")
    return keys


def _look(raw: dict) -> Look:
    look = Look(**raw)
    if look.style not in STYLES or not re.fullmatch(r"#[0-9A-Fa-f]{6}", look.colour):
        raise ValueError("unknown style or colour")
    return Look(look.style, look.colour, _number(0, 100)(look.opacity), _number(1, 8)(look.width), bool(look.tick))


def _number(low: int, high: int):
    def check(raw: int) -> int:
        if type(raw) is not int or not low <= raw <= high:
            raise ValueError("out of range")
        return raw

    return check


def _one_of(sizes: tuple[int, ...]):
    def check(raw: int) -> int:
        if type(raw) is not int or raw not in sizes:
            raise ValueError("unknown size")
        return raw

    return check


def _optional(read):
    return lambda raw: None if raw is None else read(raw)


def _position(raw: list) -> tuple[int, int]:
    x, y = raw
    return int(x), int(y)


_READ = {
    "keys": _keys,
    "red": _look,
    "green": _look,
    "grid_lines": bool,
    "label_seconds": _number(5, 60),
    "bar_scale": _number(70, 200),
    "bar_width": _optional(_number(100, 10_000)),
    "bar_position": _optional(_position),
    "prices_place": _optional(lambda raw: Rect(*(int(raw[k]) for k in ("x", "y", "w", "h")))),
    "monitors": str,
    "remind_hours": _number(0, 72),
    "people": _number(1, 99),
    "window_size": _one_of(SIZES),
    "prices_size": _one_of(PRICES_SIZES),
}
