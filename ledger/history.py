"""Sales History reader. Positions are pixels of a 2560x1440 game window."""

import re
from dataclasses import dataclass
from decimal import Decimal

import numpy as np
from PIL import Image, ImageOps

from ledger.items import CURRENCIES, Price, canonical
from ledger.ocr import Line, ReadError, read_lines

__all__ = ["HistoryPage", "PanelNotOpen", "ReadError", "Row", "read_history"]

LIST = (903, 80, 1523, 1155)
NAME_X = 1004
ROW_PITCH = 94
CUT_X = 1472
SEARCH = (1110, 1162, 1395, 1198)
BAR_X, BAR_TOP, BAR_BOTTOM = 1548, 88, 1148
VISIBLE_ROWS = 11.4

_AMOUNT = re.compile(r"([0-9IlL|Oo ]+)[xX]")


class PanelNotOpen(ReadError):
    """The panel is not on the screen at all."""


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


def read_history(window: Image.Image) -> HistoryPage:
    left, top, right, bottom = LIST
    marks = [(canonical(line.text), line.y + top) for line in read_lines(window.crop((left, top, NAME_X - 8, bottom)))]
    sold = [y for text, y in marks if text.startswith("S01D")]
    paid = [y for text, y in marks if text.startswith("F0R")]
    if not sold and not paid:
        raise PanelNotOpen("Open Sales History first")
    lines = [_moved(line, NAME_X - 6, top) for line in read_lines(window.crop((NAME_X - 6, top, right, bottom)))]
    rows = []
    for y in sold:
        price_y = next((p for p in paid if 30 <= p - y <= 52), None)
        if price_y is not None:
            rows.append(_row(window, lines, y, price_y))
    at_top, at_end, offset, has_bar = _scrollbar(window)
    _check_complete(rows, has_bar)
    filtered = not any("SEARCHHERE" in re.sub(r"\W", "", x.text.upper()) for x in read_lines(window.crop(SEARCH)))
    return HistoryPage(tuple(rows), filtered, at_top, at_end, offset)


def _moved(line: Line, x: int, y: int) -> Line:
    words = tuple((text, at + x) for text, at in line.words)
    return Line(line.text, line.x + x, line.y + y, line.right + x, line.bottom + y, words)


def _row(window: Image.Image, lines: list[Line], y: int, price_y: int) -> Row:
    name = next((line for line in lines if abs(line.y - y) <= 12 and line.x <= NAME_X + 20), None)
    if name is None:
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
    currency = " ".join(text for text, _ in words[start:])
    known = next((c for c in CURRENCIES.values() if canonical(c) in canonical(currency)), None)
    # The orb picture between amount and name confuses the text recognition, so the amount is also read alone.
    # Every reading that finds an amount must find the same one.
    amounts = {_amount(" ".join(text for text, _ in words[:start]))}
    for left, gap, zoom in ((910, 34, 4), (910, 39, 4), (NAME_X - 4, 34, 4), (NAME_X - 4, 39, 3), (910, 34, 3)):
        alone = window.crop((left, y - 6, max(words[start][1] - gap, NAME_X + 24), y + 24))
        amounts.add(_amount(" ".join(line.text for line in read_lines(ImageOps.expand(alone, 12, (12, 10, 8)), zoom))))
    amounts.discard(None)
    return Price(amounts.pop(), known or currency.title()) if len(amounts) == 1 else None


def _amount(text: str) -> Decimal | None:
    match = _AMOUNT.search(re.sub(r"(?i)f[o0]r:?", "", text))
    digits = canonical(match.group(1)) if match else ""
    return Decimal(digits) if digits.isdigit() and int(digits) > 0 else None


def _scrollbar(window: Image.Image) -> tuple[bool, bool, float, bool]:
    column = np.asarray(window.crop((BAR_X, BAR_TOP, BAR_X + 1, BAR_BOTTOM)), dtype=int).sum(axis=2)[:, 0]
    bright = np.flatnonzero(column > 150)
    if not len(bright):
        return True, True, 0.0, False
    first, last, track = int(bright[0]), int(bright[-1]), BAR_BOTTOM - BAR_TOP
    handle = last - first + 1
    free = track - handle
    total = VISIBLE_ROWS * track / handle
    offset = first / free * (total - VISIBLE_ROWS) if free > 0 else 0.0
    return first <= 6, track - 1 - last <= 6, offset, True


def _check_complete(rows: list[Row], has_bar: bool) -> None:
    """A popup over the list hides rows, which must never look like a shorter list."""
    gaps = [b.y - a.y for a, b in zip(rows, rows[1:], strict=False)]
    reaches_ends = bool(rows) and (rows[0].y < LIST[1] + ROW_PITCH + 30) and (rows[-1].y > LIST[3] - 2 * ROW_PITCH)
    if any(abs(gap - ROW_PITCH) > 8 for gap in gaps) or not rows or (has_bar and not reaches_ends):
        raise ReadError("Move the mouse off the list")
