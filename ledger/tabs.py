"""Merchant tab reader. Positions are pixels of a 2560x1440 game window."""

import io
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from ledger.items import canonical
from ledger.ocr import PanelNotOpen, ReadError, read_lines

GRID_X, GRID_Y, PITCH, CELLS = 23, 216, 70, 12
SAME_ICON = 6.0
EMPTY_MAX = 1.5  # an empty slot differs by 0, a dark popup by 2.5 or more, items by 14 or more
BORDER_MIN = 0.92  # borders have 0.95 or more; less means that art lies over the line
CROSSING_MIN = 4  # pixels of art on both sides of a line; measured: 0 between two items, 6 or more in a staff
STRIP_X, STRIP_RIGHT, STRIP_Y, STRIP_BOTTOM = 57, 880, 178, 208
LIST_X, LIST_RIGHT, LIST_Y, LIST_ROW = 917, 1038, 170, 31.5
MAX_ITEM = (2, 4)
COVERED = "Move the mouse off the grid"
NAMES = "Could not read the tab names. Use Solo # and Guild #"


@dataclass(frozen=True)
class GridItem:
    col: int
    row: int
    w: int
    h: int
    icon: bytes


@dataclass(frozen=True)
class StripTab:
    name: str
    group: str
    x: int
    right: int
    selected: bool


@dataclass(frozen=True)
class TabReading:
    name: str
    group: str
    items: tuple[GridItem, ...]
    strip: tuple[StripTab, ...]


def read_tab(window: Image.Image, empty_slot: bytes | None = None) -> TabReading:
    _check_border(np.asarray(window.crop((0, 0, 880, 1070)), dtype=int))
    strip = read_strip(window)
    tab = next(t for t in strip if t.selected)
    return TabReading(tab.name, tab.group, read_grid(window, empty_slot), strip)


def cell_at(x: int, y: int) -> tuple[int, int] | None:
    col, row = (x - GRID_X) // PITCH, (y - GRID_Y) // PITCH
    return (col, row) if 0 <= col < CELLS and 0 <= row < CELLS else None


# The tab names


def parse_tab_name(text: str, colour: str) -> tuple[str, str] | None:
    """Name and group, if the text is Solo # on green or Guild # on purple."""
    word, group = ("Solo", "SOLO") if colour == "green" else ("Guild", "GUILD")
    letters = re.sub(r"[^A-Z0-9]", "", canonical(text))
    start = canonical(word)
    number = letters.removeprefix(start)
    if not letters.startswith(start) or not number.isdigit() or int(number) == 0:
        return None
    return f"{word} {int(number)}", group


def read_strip(window: Image.Image) -> tuple[StripTab, ...]:
    pixels = np.asarray(window.crop((0, 0, STRIP_RIGHT, STRIP_BOTTOM)), dtype=int)
    runs = _tab_runs(pixels)
    if not runs:
        raise PanelNotOpen("Open a merchant tab first")
    light = [_fill_brightness(pixels, *run) for run in runs]
    selected = [n for n, run in enumerate(runs) if light[n] >= 1.15 * _usual(light, runs, run[2])]
    parsed = [_read_name(window, *run) for run in runs]
    if any(parsed[n] is None for n in selected):
        raise ReadError("Rename this tab to Solo # or Guild #, or scroll it fully into view")
    if None in parsed[1:-1]:  # a tab cut off at either end is ignored
        raise ReadError(NAMES)
    found = [
        StripTab(*name, x, right, n in selected)
        for n, (name, (x, right, _)) in enumerate(zip(parsed, runs, strict=True))
        if name is not None
    ]
    if sum(t.selected for t in found) != 1:
        raise ReadError("Could not see which tab is open")
    check_order([t.name for t in found])
    return tuple(found)


def _read_name(window: Image.Image, x: int, right: int, colour: str) -> tuple[str, str] | None:
    crop = ImageOps.expand(window.crop((x, STRIP_Y, right, STRIP_BOTTOM)), 40, "black")
    return parse_tab_name(" ".join(line.text for line in read_lines(crop, 4)), colour)


def check_order(names: list[str]) -> None:
    for word in ("Solo", "Guild"):
        numbers = [int(n.split()[1]) for n in names if n.startswith(word)]
        if any(b <= a for a, b in zip(numbers, numbers[1:], strict=False)):
            raise ReadError(NAMES)


def border_colours(pixels: np.ndarray) -> dict[str, np.ndarray]:
    red, green, blue = pixels[..., 0], pixels[..., 1], pixels[..., 2]
    return {
        "green": (green > red + 8) & (green > 45) & (blue < 30),
        "purple": (red > 45) & (green < 25) & (blue > 25),
    }


def _tab_runs(pixels: np.ndarray) -> list[tuple[int, int, str]]:
    runs = []
    for colour, mask in border_colours(pixels[[182, 186, 202], STRIP_X:]).items():
        columns = np.flatnonzero(mask.any(axis=0)) + STRIP_X
        if not len(columns):
            continue
        # Tall letters interrupt the fill by up to 9 pixels, tabs are 16 apart.
        for part in np.split(columns, np.flatnonzero(np.diff(columns) > 10) + 1):
            if part[-1] + 1 - part[0] >= 30:
                runs.append((int(part[0]), int(part[-1]) + 1, colour))
    return sorted(runs)


def _fill_brightness(pixels: np.ndarray, x: int, right: int, colour: str) -> float:
    rows = pixels[[182, 186, 202], x:right]
    return float(np.median(rows[border_colours(rows)[colour]].sum(axis=1)))


def _usual(light: list[float], runs: list[tuple[int, int, str]], colour: str) -> float:
    """Brightness of an unselected tab of this colour, or its known value if only one is visible."""
    same = [value for value, run in zip(light, runs, strict=True) if run[2] == colour]
    return min(same) if len(same) > 1 else UNSELECTED[colour]


UNSELECTED = {"green": 131.0, "purple": 113.0}


def read_tab_list(window: Image.Image) -> tuple[int, int | None]:
    """The game's list of all tabs beside the grid: how many rows, and which one has the arrow of the open tab."""
    pixels = np.asarray(window.crop((0, 0, LIST_RIGHT, window.height)), dtype=int)
    rows, opened = 0, None
    while (top := round(LIST_Y + rows * LIST_ROW)) + 28 <= window.height:
        fill = border_colours(pixels[top + 4 : top + 28, LIST_X + 2 : LIST_X + 10])
        if max(mask.mean() for mask in fill.values()) < 0.9:
            break
        arrow = pixels[top + 4 : top + 28, LIST_X - 27 : LIST_X - 3]
        if (arrow[..., 0] > arrow[..., 1] + 40).sum() >= 20:  # measured: 63 beside the open tab, 0 beside others
            opened = rows
        rows += 1
    return rows, opened


# The grid


def read_grid(window: Image.Image, empty_slot: bytes | None = None) -> tuple[GridItem, ...]:
    pixels = np.asarray(window.crop((0, 0, 880, 1070)), dtype=int)
    _check_border(pixels)
    empty = empty_picture(empty_slot)
    used = {(c, r) for c in range(CELLS) for r in range(CELLS) if _is_used(pixels, c, r, empty)}
    items = [_item(window, group, used) for group in _groups(pixels, used)]
    return tuple(sorted(items, key=lambda i: (i.row, i.col)))


def has_unclear_borders(window: Image.Image, empty_slot: bytes | None) -> bool:
    """Is any line between items neither clearly a border nor clearly seen through one item?"""
    pixels = np.asarray(window.crop((0, 0, 880, 1070)), dtype=int)
    empty, light = empty_picture(empty_slot), pixels.sum(axis=2)
    used = {(c, r) for c in range(CELLS) for r in range(CELLS) if _is_used(pixels, c, r, empty)}
    lines = [(c, r, False) for c, r in used if (c - 1, r) in used]
    lines += [(c, r, True) for c, r in used if (c, r - 1) in used]
    return any(0.8 <= line_share(light, *line) < 0.95 for line in lines)


def icon_difference(a: bytes, b: bytes) -> float:
    return float(np.abs(_icon_pixels(a) - _icon_pixels(b)).mean())


def only_light_differs(a: bytes, b: bytes) -> bool:
    """The same picture, but darker or brighter."""
    first, second = _icon_pixels(a), _icon_pixels(b)
    scaled = second * (first.mean() / max(second.mean(), 1))
    return float(np.abs(first - scaled).mean()) <= SAME_ICON


def slot_difference(pixels: np.ndarray, col: int, row: int, empty: np.ndarray) -> float:
    x, y, inner = GRID_X + col * PITCH, GRID_Y + row * PITCH, empty[6:64, 6:64]
    best = float("inf")
    for dy in (0, -1, 1, -2, 2):
        for dx in (0, -1, 1, -2, 2):
            part = pixels[y + 6 + dy : y + 64 + dy, x + 6 + dx : x + 64 + dx]
            best = min(best, float(np.abs(part - inner).mean()))
            if best == 0:
                return best
    return best


def line_share(light: np.ndarray, col: int, row: int, across: bool) -> float:
    """How much of the line at the left (or, if across, top) edge of a slot looks like an item border."""
    return _line(light, col, row, across)[0]


def _line(light: np.ndarray, col: int, row: int, across: bool) -> tuple[float, int]:
    """The same share, and where the line lies in the 13 pixels around the edge."""
    x, y = GRID_X + col * PITCH, GRID_Y + row * PITCH
    if across:
        band = light[y - 6 : y + 7, x + 3 : x + 67].T
    else:
        band = light[y + 3 : y + 67, x - 6 : x + 7]
    # The line is one pixel wide and lies 0 to 2 pixels before the slot.
    shares = []
    for at in (4, 5, 6):
        line, before, after = band[:, at], band[:, at - 1], band[:, at + 1]
        shares.append((float(((line > before + 15) & (line > after + 15)).mean()), at))
    return max(shares)


def _check_border(pixels: np.ndarray) -> None:
    height, width = pixels.shape[:2]
    end_x, end_y = GRID_X + CELLS * PITCH, GRID_Y + CELLS * PITCH
    if height < end_y + 6 or width < end_x + 7:
        raise PanelNotOpen("Open a merchant tab first")
    sides = {
        "left": pixels[GRID_Y:end_y, GRID_X - 6 : GRID_X].transpose(1, 0, 2),
        "right": pixels[GRID_Y:end_y, end_x : end_x + 7].transpose(1, 0, 2),
        "top": pixels[GRID_Y - 6 : GRID_Y, GRID_X:end_x],
        "bottom": pixels[end_y : end_y + 6, GRID_X:end_x],
    }
    shares = []
    for colour in ("green", "purple"):
        shares.append([float(border_colours(side)[colour].any(axis=0).mean()) for side in sides.values()])
    best = max(shares, key=min)
    if min(best) >= 0.95:
        return
    if sum(share >= 0.95 for share in max(shares, key=sum)) >= 2:
        raise ReadError(COVERED)
    raise PanelNotOpen("Open a merchant tab first")


@cache
def empty_picture(empty_slot: bytes | None) -> np.ndarray:
    source = io.BytesIO(empty_slot) if empty_slot else Path(__file__).parent / "assets" / "empty_slot.png"
    with Image.open(source) as picture:
        return np.asarray(picture.convert("RGB"), dtype=int)


def _is_used(pixels: np.ndarray, col: int, row: int, empty: np.ndarray) -> bool:
    if slot_difference(pixels, col, row, empty) < EMPTY_MAX:
        return False
    x, y = GRID_X + col * PITCH, GRID_Y + row * PITCH
    slot = pixels[y + 3 : y + 67, x + 3 : x + 67]
    edge = np.concatenate([part.reshape(-1, 3) for part in (slot[:3], slot[-3:], slot[:, :3], slot[:, -3:])])
    grey = edge.max(axis=1) - edge.min(axis=1) < 12
    coloured, dark = 1 - grey.mean(), (grey & (edge.sum(axis=1) < 90)).mean()
    # Items stand on a coloured background, a popup is dark grey. Grey art can hide the background, but is brighter.
    if coloured < 0.2 or (coloured < 0.4 and dark > 0.5):
        raise ReadError(COVERED)
    return True


def _groups(pixels: np.ndarray, used: set[tuple[int, int]]) -> list[set[tuple[int, int]]]:
    """The slots of each item.

    The game draws its grid over every item, so an unbroken line proves nothing: a corner without art looks like a slot
    of its own. Only art that crosses a line joins two slots. Items are rectangles, which gives the corners.
    """
    light = pixels.sum(axis=2)
    groups: list[set[tuple[int, int]]] = []
    for start in used:
        if any(start in group for group in groups):
            continue
        group = _rectangle(_joined(pixels, light, used, start))
        while touching := [g for g in groups if g & group]:
            groups = [g for g in groups if g not in touching]
            group = _rectangle(group.union(*touching))
        groups.append(group)
    return groups


def _rectangle(group: set[tuple[int, int]]) -> set[tuple[int, int]]:
    cols, rows = [c for c, _ in group], [r for _, r in group]
    return {(c, r) for c in range(min(cols), max(cols) + 1) for r in range(min(rows), max(rows) + 1)}


def _joined(
    pixels: np.ndarray, light: np.ndarray, used: set[tuple[int, int]], start: tuple[int, int]
) -> set[tuple[int, int]]:
    group, todo = {start}, [start]
    while todo:
        col, row = todo.pop()
        for near, edge, across in (
            ((col - 1, row), (col, row), False),
            ((col + 1, row), (col + 1, row), False),
            ((col, row - 1), (col, row), True),
            ((col, row + 1), (col, row + 1), True),
        ):
            if near not in used or near in group:
                continue
            share, at = _line(light, *edge, across)
            crossed = across and (_art_crosses(pixels, *edge, at) or _handle_crosses(pixels, used, *edge, at))
            if share < BORDER_MIN or crossed:
                group.add(near)
                todo.append(near)
    return group


def _art_crosses(pixels: np.ndarray, col: int, row: int, at: int) -> bool:
    """Does art go on below the line at the top of a slot?

    A dark staff is as bright as the line and does not break it. Only for lines across: side by side, two items can
    touch, and an item two slots wide has other lines that join it.
    """
    x = GRID_X + col * PITCH
    art = _art_near_line(pixels, x + 3, x + 67, row)
    return _goes_on(art[at - 2], art[at + 3])


def _handle_crosses(pixels: np.ndarray, used: set[tuple[int, int]], col: int, row: int, at: int) -> bool:
    """The same for a thin handle that runs along the line between two columns, where no slot is looked at."""
    for x, other in ((GRID_X + col * PITCH, col - 1), (GRID_X + (col + 1) * PITCH, col + 1)):
        if (other, row) in used and (other, row - 1) in used:
            line, sides = GRID_Y + row * PITCH - 6 + at, (slice(x - 32, x), slice(x, x + 32))
            above = np.hstack([_art(pixels[line - 9 : line - 1, side])[-1] for side in sides])
            below = np.hstack([_art(pixels[line + 3 : line + 11, side])[0] for side in sides])
            for part in (above, below):
                part[31] = part[30] & part[32]  # the line down is no art, but what shows on both sides of it covers it
                part[:24] = part[40:] = False
            if above[31] and below[31] and _goes_on(above, below):
                return True
    return False


def _art(part: np.ndarray) -> np.ndarray:
    """What differs from the background: its one flat colour is the most common one, also behind a large item.

    Each side of a line is looked at alone, because one item can be red and the one beside it blue.
    """
    _, where, count = np.unique(part.reshape(-1, 3) // 8, axis=0, return_inverse=True, return_counts=True)
    background = part.reshape(-1, 3)[where.reshape(-1) == count.argmax()].mean(axis=0)
    return np.abs(part - background).sum(axis=2) > 24


def _art_near_line(pixels: np.ndarray, left: int, right: int, row: int) -> np.ndarray:
    y = GRID_Y + row * PITCH
    band = pixels[y - 6 : y + 7, left:right]
    return np.abs(band - np.median(band, axis=1, keepdims=True)).sum(axis=2) > 24


def _goes_on(above: np.ndarray, below: np.ndarray) -> bool:
    """Only right beside the line. One pixel further away, two items that nearly touch would look like one."""
    leaning = below.copy()  # art may lean by a pixel
    leaning[1:] |= below[:-1]
    leaning[:-1] |= below[1:]
    return bool((above & leaning).sum() >= CROSSING_MIN)


def _item(window: Image.Image, group: set[tuple[int, int]], used: set[tuple[int, int]]) -> GridItem:
    cols, rows = [c for c, _ in group], [r for _, r in group]
    col, row = min(cols), min(rows)
    w, h = max(cols) - col + 1, max(rows) - row + 1
    if not group <= used or w > MAX_ITEM[0] or h > MAX_ITEM[1]:
        raise ReadError(COVERED)
    x, y = GRID_X + col * PITCH, GRID_Y + row * PITCH
    picture = window.crop((x + 3, y + 3, x + w * PITCH - 3, y + h * PITCH - 3)).resize((32, 32), Image.Resampling.BOX)
    data = io.BytesIO()
    picture.save(data, "PNG")
    return GridItem(col, row, w, h, data.getvalue())


def _icon_pixels(icon: bytes) -> np.ndarray:
    with Image.open(io.BytesIO(icon)) as picture:
        return np.asarray(picture.convert("RGB"), dtype=int)
