"""Sales History reader. Positions are pixels of a 2560x1440 game window."""

import re
from dataclasses import dataclass
from decimal import Decimal

import numpy as np
from PIL import Image, ImageOps

from ledger.items import CURRENCIES, Price, canonical
from ledger.ocr import Line, PanelNotOpen, ReadError, read_lines

__all__ = [
    "HistoryPage",
    "PanelNotOpen",
    "Popup",
    "ReadError",
    "Row",
    "read_history",
    "read_popup",
    "stats_agree",
]

LIST = (903, 80, 1523, 1155)
NAME_X = 1004
ROW_PITCH = 93.65
PRICE_BELOW = 40
CUT_X = 1455  # a cut name can end here if its last letter was not read
SEARCH = (1110, 1162, 1395, 1198)
BAR_X, BAR_TOP, BAR_BOTTOM = 1548, 88, 1148
VISIBLE_ROWS = 11.4
BAR_MARGIN = 4  # the handle never touches the ends of its track
FIRST_ROW_Y = 103  # when scrolled to the top

CURRENCY_NAMES = (
    *CURRENCIES.values(),
    "Regal Orb",
    "Vaal Orb",
    "Artificer's Orb",
    "Orb of Alchemy",
    "Orb of Annulment",
    "Orb of Augmentation",
    "Orb of Chance",
    "Orb of Transmutation",
    "Mirror of Kalandra",
)

_AMOUNT = re.compile(r"(?<![\w.,])([0-9IlL|Oo ]+|[0-9IlL|Oo]{1,3}(?:,[0-9IlL|Oo]{3})+)[xX]")


@dataclass(frozen=True)
class Row:
    name: str
    maybe_cut: bool
    price: Price | None
    y: int
    price_y: int
    name_right: int


@dataclass(frozen=True)
class HistoryPage:
    rows: tuple[Row, ...]
    filtered: bool
    at_top: bool
    at_end: bool
    offset: float  # estimated number of rows above the first one


@dataclass(frozen=True)
class Popup:
    name: str
    lines: tuple[str, ...]
    stat_lines: tuple[str, ...]


def read_history(window: Image.Image) -> HistoryPage:
    left, top, right, bottom = LIST
    marks = [(canonical(line.text), line.y + top) for line in read_lines(window.crop((left, top, NAME_X - 8, bottom)))]
    # The name line of a row: where SOLD: is, or 40 px above FOR:.
    found = [y for text, y in marks if text.startswith("S01D")]
    found += [y - PRICE_BELOW for text, y in marks if text.startswith("F0R") and y - PRICE_BELOW >= top]
    if not found:
        raise PanelNotOpen("Open Sales History first")
    lines = [_moved(line, NAME_X - 6, top) for line in read_lines(window.crop((NAME_X - 6, top, right, bottom)))]
    at_top, at_end, offset, has_bar = _scrollbar(window)
    rows = tuple(_row(window, lines, y) for y in _row_places(found, has_bar))
    offset = max(0.0, offset + (rows[0].y - FIRST_ROW_Y) / ROW_PITCH)
    at_top = at_top and (not has_bar or abs(rows[0].y - FIRST_ROW_Y) <= 12)  # in a long list the handle hardly moves
    filtered = not any("SEARCHHERE" in re.sub(r"\W", "", x.text.upper()) for x in read_lines(window.crop(SEARCH)))
    return HistoryPage(rows, filtered, at_top, at_end, offset)


def _moved(line: Line, x: int, y: int) -> Line:
    words = tuple((text, at + x) for text, at in line.words)
    return Line(line.text, line.x + x, line.y + y, line.right + x, line.bottom + y, words)


def _row_places(found: list[int], has_bar: bool) -> list[int]:
    """Name line of every row that is fully visible. Rows hidden by a popup must never look like a shorter list."""
    first = min(found)
    if any(_off_row(y, first) > 7 for y in found):
        raise ReadError("Move the mouse off the list")
    places = [first + n * ROW_PITCH for n in range(-12, 13)]
    last = LIST[3] if has_bar else max(found) + 10
    return [round(y) for y in places if LIST[1] + 2 <= y <= last and y + PRICE_BELOW + 20 <= LIST[3]]


def _off_row(y: int, row_y: int) -> float:
    """Distance to the name line of the nearest row."""
    return abs((y - row_y + ROW_PITCH / 2) % ROW_PITCH - ROW_PITCH / 2)


def _row(window: Image.Image, lines: list[Line], y: int) -> Row:
    name = next((line for line in lines if abs(line.y - y) <= 12 and line.x <= NAME_X + 20), None)
    price_y = y + PRICE_BELOW
    if name is None or not any(abs(line.y - price_y) <= 12 for line in lines):
        raise ReadError("Move the mouse off the list")
    maybe_cut = name.right >= CUT_X
    text = re.sub(r"[\s.\u2026]+$", "", name.text) if maybe_cut else name.text
    return Row(text, maybe_cut, _price(window, lines, price_y), name.y, price_y, name.right)


def _price(window: Image.Image, lines: list[Line], y: int) -> Price | None:
    words = sorted((w for line in lines if abs(line.y - y) <= 12 for w in line.words), key=lambda w: w[1])
    start = next(
        (n for n, (text, _) in enumerate(words) if re.search(r"[A-Za-z]{3}", text) and not _amount(text)), None
    )
    if start is None:
        return None
    alone = window.crop((words[start][1] - 6, y - 6, LIST[2], y + 24))
    currency = _currency(" ".join(text for text, _ in words))
    currency = currency or _currency(" ".join(line.text for line in read_lines(alone, 3)))
    if currency is None:
        return None
    # The orb picture between amount and name confuses the text recognition, so the amount is also read alone.
    # Every reading that finds an amount must find the same one.
    amounts = {_amount(" ".join(text for text, _ in words[:start]))}
    for left, gap, zoom in ((910, 34, 4), (910, 39, 4), (NAME_X - 4, 34, 4), (NAME_X - 4, 39, 3), (910, 34, 3)):
        alone = window.crop((left, y - 6, max(words[start][1] - gap, NAME_X + 24), y + 24))
        amounts.add(_amount(" ".join(line.text for line in read_lines(ImageOps.expand(alone, 12, (12, 10, 8)), zoom))))
    amounts.discard(None)
    return Price(amounts.pop(), currency) if len(amounts) == 1 else None


def _currency(text: str) -> str | None:
    """Only complete names count. A misread name must not become a price."""
    read = canonical(text)
    name = next((c for c in CURRENCY_NAMES if canonical(c) in read), None)
    better = next((word for word in ("Greater", "Perfect") if canonical(word) in read), None)
    return f"{better} {name}" if name and better else name


def _amount(text: str) -> Decimal | None:
    match = _AMOUNT.search(re.sub(r"(?i)f[o0]r:?", "", text))
    digits = canonical(match.group(1).replace(",", "")) if match else ""
    return Decimal(digits) if digits.isdigit() and int(digits) > 0 else None


def _scrollbar(window: Image.Image) -> tuple[bool, bool, float, bool]:
    column = np.asarray(window.crop((BAR_X, BAR_TOP, BAR_X + 1, BAR_BOTTOM)), dtype=int).sum(axis=2)[:, 0]
    bright = np.flatnonzero(column > 150)
    if not len(bright):
        return True, True, 0.0, False
    first, last, track = int(bright[0]), int(bright[-1]), BAR_BOTTOM - BAR_TOP
    handle = last - first + 1 + BAR_MARGIN
    travel = track - handle - BAR_MARGIN
    total = VISIBLE_ROWS * track / handle
    offset = max(0, first - BAR_MARGIN) / travel * (total - VISIBLE_ROWS) if travel > 0 else 0.0
    return first <= 6, track - 1 - last <= 6, offset, True


def scroll_handles(window: Image.Image) -> list[tuple[int, int]]:
    """Top and height of everything bright on the scrollbar. Behind a popup the handle is darker."""
    column = np.asarray(window.crop((BAR_X, BAR_TOP, BAR_X + 1, BAR_BOTTOM)), dtype=int).sum(axis=2)[:, 0]
    bright = np.flatnonzero(column > 60)
    parts = np.split(bright, np.flatnonzero(np.diff(bright) > 3) + 1)
    return [(int(p[0]), int(p[-1] - p[0]) + 1) for p in parts if len(p) > 20]


def was_scrolled(before: list[tuple[int, int]], window: Image.Image) -> bool:
    """Is the handle somewhere else? If a popup hides it, nothing can be said."""
    if not before:
        return False
    top, height = max(before, key=lambda part: part[1])
    now = [at for at, size in scroll_handles(window) if abs(size - height) <= 6]
    return bool(now) and all(abs(at - top) > 3 for at in now)


def read_popup(window: Image.Image, name: str, maybe_cut: bool, row_y: int) -> Popup | None:
    """The hover popup of this item, whose row is at row_y. The dimmed list behind it is removed."""
    pixels = np.asarray(window, dtype=np.uint8)
    bright = pixels.max(axis=2) >= 135
    page = Image.fromarray(np.where(bright, 0, 255).astype(np.uint8))
    lines = read_lines(page)
    best = _popup_lines(lines, name, maybe_cut, row_y)
    for middle in () if best else sorted(lines, key=lambda x: x.x - x.right)[:8]:
        # On a whole screen the recognition sometimes drops a line. It is more reliable on the popup alone.
        part = [x for x in lines if abs(_centre(x) - _centre(middle)) <= 12 and abs(x.y - middle.y) <= 700]
        if len(part) < 3:
            continue
        left, top = max(0, min(x.x for x in part) - 30), max(0, min(x.y for x in part) - 75)
        right, bottom = max(x.right for x in part) + 30, max(x.bottom for x in part) + 20
        again = [_moved(x, left, top) for x in read_lines(page.crop((left, top, right, bottom)))]
        best = _popup_lines(again, name, maybe_cut, row_y)
        if best:
            break
    if best is None:
        return None
    text, below = best
    return Popup(text, tuple(x.text for x in below), tuple(x.text for x in below if _is_stat(x, pixels, bright)))


def _popup_lines(lines: list[Line], name: str, maybe_cut: bool, row_y: int) -> tuple[str, list[Line]] | None:
    """The name in the popup's header, on one or two lines, and everything below it."""
    wanted, best = canonical(name), None
    for line in lines:
        second = [x for x in lines if 15 <= x.y - line.y <= 45 and abs(_centre(x) - _centre(line)) <= 12][:1]
        for header in ([line], [line, *second]):
            text = " ".join(part.text for part in header)
            matches = canonical(text).startswith(wanted) if maybe_cut else canonical(text) == wanted
            if not matches or (abs(line.x - NAME_X) <= 20 and _off_row(line.y, row_y) <= 12):
                continue
            below = [x for x in lines if x.y > header[-1].bottom - 4 and abs(_centre(x) - _centre(line)) <= 12]
            if below and (best is None or len(below) > len(best[1])):
                best = (text, below)
    return best


def stats_agree(stats: tuple[str, ...], popup: Popup) -> bool:
    """All stats are the same. The game may wrap long ones and adds up equal kinds."""
    return _agree(stats, popup) or _agree(_added_up(stats), popup)


def _centre(line: Line) -> float:
    return (line.x + line.right) / 2


def _is_stat(line: Line, pixels: np.ndarray, bright: np.ndarray) -> bool:
    box = np.s_[line.y : line.bottom, line.x : line.right]
    if not bright[box].any() or len(re.findall(r"[A-Za-z]", line.text)) < 4:
        return False
    red, _, blue = pixels[box][bright[box]].mean(axis=0)
    return blue > 200 and red < 170 and not canonical(line.text).startswith(canonical("Grants Skill"))


def _agree(stats: tuple[str, ...], popup: Popup) -> bool:
    shown = "".join(map(canonical, popup.lines))
    known = [canonical(s) for s in stats]
    in_popup = all(re.search(r"(?<![0-9.])" + re.escape(s), shown) for s in known)
    # A wrapped stat continues on the next line, so lines are compared with the stats they can be part of.
    return in_popup and all(any(canonical(line) in s for s in known) for line in popup.stat_lines)


def _added_up(stats: tuple[str, ...]) -> tuple[str, ...]:
    sums: dict[str, Decimal] = {}
    for stat in stats:
        numbers = re.findall(r"\d+(?:\.\d+)?", stat)
        kind = re.sub(r"\d+(?:\.\d+)?", "#", stat, count=1) if len(numbers) == 1 else stat
        sums[kind] = sums.get(kind, Decimal(0)) + (Decimal(numbers[0]) if len(numbers) == 1 else 0)
    return tuple(kind.replace("#", str(total), 1) for kind, total in sums.items())
