"""Where things are on this screen: calibration, coordinates and the places of the app's own elements.

The readers work in the pixels of a 2560x1440 game window (reference pixels). Layout converts.
"""

import io
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from ledger import tabs
from ledger.ocr import PanelNotOpen, ReadError

EMPTY_SLOT = Path(__file__).parent / "assets" / "empty_slot.png"
WIDTH, HEIGHT = 2560, 1440
SEARCH = 15  # how far the interface may be shifted, in reference pixels
# Centres of the four lines of the grid border, measured with _line on the reference screenshots.
LEFT, RIGHT, TOP, BOTTOM = 19.97, 865.91, 212.81, 1058.91


class CalibrationError(ReadError):
    """This screen cannot be used yet. `step` names what failed."""

    def __init__(self, message: str, step: str):
        super().__init__(message)
        self.step = step


@dataclass(frozen=True)
class Layout:
    width: int
    height: int
    grid_x: float
    grid_y: float
    pitch: float
    empty_slot: bytes


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    w: int
    h: int


GRID_AREA = Rect(23, 216, 840, 840)
HISTORY_AREA = Rect(903, 80, 660, 1130)
BAR_AREA = Rect(60, 1064, 805, 72)
PRICES_AREA = Rect(890, 130, 680, 1020)
BAR_HEIGHT = 64


def expected_layout(width: int, height: int) -> Layout:
    """Where the interface should be before anything was measured."""
    scale = height / HEIGHT
    grid = tabs.GRID_X * scale, tabs.GRID_Y * scale, tabs.PITCH * scale
    return Layout(width, height, *grid, EMPTY_SLOT.read_bytes())


def calibrate(window: Image.Image, corners: tuple[int, int, int, int] | None = None) -> Layout:
    """Measure the grid in the picture. `corners` are two opposite corners of the slots, set by hand."""
    expected = expected_layout(window.width, window.height)
    if corners:
        x1, y1, x2, y2 = corners
        if not all(0.5 < side / tabs.CELLS / expected.pitch < 2 for side in (x2 - x1, y2 - y1)):
            raise CalibrationError("Put one on the top left and one on the bottom right corner", "corners")
        origin = x1, y1, ((x2 - x1) + (y2 - y1)) / (2 * tabs.CELLS)
    else:
        origin = _find_grid(np.asarray(window, dtype=int), expected.pitch / tabs.PITCH)
    found = Layout(window.width, window.height, *origin, expected.empty_slot)
    reference = to_reference(window, found)
    found = Layout(window.width, window.height, *origin, _learn_empty_slot(reference))
    _self_check(reference, found)
    return found


def still_fits(window: Image.Image, layout: Layout) -> bool:
    """False if the merchant grid is clearly somewhere else than calibrated."""
    try:
        x, y, pitch = _find_grid(np.asarray(window, dtype=int), layout.height / HEIGHT)
    except CalibrationError:
        return True
    return abs(x - layout.grid_x) <= 1 and abs(y - layout.grid_y) <= 1 and abs(pitch - layout.pitch) <= 0.1


def to_reference(window: Image.Image, layout: Layout) -> Image.Image:
    """The picture as it would look at 2560x1440. Unchanged if it already fits."""
    off = max(abs(layout.grid_x - tabs.GRID_X), abs(layout.grid_y - tabs.GRID_Y))
    if off <= 0.5 and abs(layout.pitch - tabs.PITCH) <= 0.05:
        return window
    scale = layout.pitch / tabs.PITCH
    size = round(window.width / scale), round(window.height / scale)
    shift_x, shift_y = layout.grid_x - tabs.GRID_X * scale, layout.grid_y - tabs.GRID_Y * scale
    affine = (scale, 0, shift_x, 0, scale, shift_y)
    return window.transform(size, Image.Transform.AFFINE, affine, Image.Resampling.BICUBIC)


def to_window(layout: Layout, x: float, y: float) -> tuple[int, int]:
    scale = layout.pitch / tabs.PITCH
    return round(layout.grid_x + (x - tabs.GRID_X) * scale), round(layout.grid_y + (y - tabs.GRID_Y) * scale)


def from_window(layout: Layout, x: float, y: float) -> tuple[int, int]:
    scale = layout.pitch / tabs.PITCH
    return round(tabs.GRID_X + (x - layout.grid_x) / scale), round(tabs.GRID_Y + (y - layout.grid_y) / scale)


def rect_to_window(layout: Layout, area: Rect) -> Rect:
    x, y = to_window(layout, area.x, area.y)
    right, bottom = to_window(layout, area.x + area.w, area.y + area.h)
    return Rect(x, y, right - x, bottom - y)


def bar_rect(layout: Layout, scale: int) -> Rect:
    """Default place of the bar in window pixels, no larger than its free strip."""
    area = rect_to_window(layout, BAR_AREA)
    height = min(area.h, round(BAR_HEIGHT * scale / 100 * layout.pitch / tabs.PITCH))
    return Rect(area.x, area.y + (area.h - height) // 2, area.w, height)


def prices_rect(window: Rect | None, primary: Rect) -> Rect:
    """Default place of the price list in screen pixels: on the game's monitor."""
    area = PRICES_AREA
    if window is None:
        return Rect(primary.x + (primary.w - area.w) // 2, primary.y + (primary.h - area.h) // 2, area.w, area.h)
    return _on_screen(window, area)


def covers(own: Rect, window: Rect, area: Rect) -> bool:
    """Does a window of the app overlap this reference area of the game?"""
    game = _on_screen(window, area)
    across = own.x < game.x + game.w and game.x < own.x + own.w
    return across and own.y < game.y + game.h and game.y < own.y + own.h


def _on_screen(window: Rect, area: Rect) -> Rect:
    scale = window.h / HEIGHT
    x, y, w, h = (round(value * scale) for value in (area.x, area.y, area.w, area.h))
    return Rect(window.x + x, window.y + y, w, h)


def _find_grid(pixels: np.ndarray, scale: float) -> tuple[float, float, float]:
    left = _line(pixels, LEFT, (TOP, BOTTOM), scale)
    right = _line(pixels, RIGHT, (TOP, BOTTOM), scale)
    top = _line(pixels.transpose(1, 0, 2), TOP, (LEFT, RIGHT), scale)
    bottom = _line(pixels.transpose(1, 0, 2), BOTTOM, (LEFT, RIGHT), scale)
    sides = [left, right, top, bottom]
    if sides.count(None) >= 3:
        raise CalibrationError("Open a merchant tab first", "merchant")
    if None in sides:
        raise CalibrationError("The grid is partly covered. Move the mouse off it", "border")
    across, down = (right - left) / (RIGHT - LEFT), (bottom - top) / (BOTTOM - TOP)
    if abs(across - down) > 0.005:
        raise CalibrationError("The slots are not square. Open Help in the app window", "square")
    found = (across + down) / 2
    x = (left + right) / 2 + (tabs.GRID_X - (LEFT + RIGHT) / 2) * found
    y = (top + bottom) / 2 + (tabs.GRID_Y - (TOP + BOTTOM) / 2) * found
    return x, y, tabs.PITCH * found


def _line(pixels: np.ndarray, expected: float, along: tuple[float, float], scale: float) -> float | None:
    """Centre of the coloured border line that runs down the picture near x = expected."""
    first = max(0, round((expected - SEARCH) * scale))
    last = round((expected + SEARCH) * scale) + 1
    start, end = round((along[0] + 2 * SEARCH) * scale), round((along[1] - 2 * SEARCH) * scale)
    part = pixels[start:end, first:last]
    if part.shape[0] < end - start or part.shape[1] < 3:
        return None
    best = None
    for mask in tabs.border_colours(part).values():
        light = np.where(mask.mean(axis=0) >= 0.95, np.where(mask, part.sum(axis=2), 0).mean(axis=0), 0)
        if light.max() > 0 and (best is None or light.max() > best.max()):
            best = light
    if best is None:
        return None
    peak, reach = int(best.argmax()), max(1, round(1.5 * scale))
    near = np.arange(max(0, peak - reach), min(len(best), peak + reach + 1))
    return first + float((near * best[near]).sum() / best[near].sum())


def _learn_empty_slot(reference: Image.Image) -> bytes:
    pixels = np.asarray(reference.crop((0, 0, 880, 1070)), dtype=int)
    bundled = tabs.empty_picture(None)
    slots = ((c, r) for r in reversed(range(tabs.CELLS)) for c in reversed(range(tabs.CELLS)))
    best = min(slots, key=lambda slot: tabs.slot_difference(pixels, *slot, bundled))
    if tabs.slot_difference(pixels, *best, bundled) > 4:
        return EMPTY_SLOT.read_bytes()
    x, y = tabs.GRID_X + best[0] * tabs.PITCH, tabs.GRID_Y + best[1] * tabs.PITCH
    data = io.BytesIO()
    reference.crop((x, y, x + tabs.PITCH, y + tabs.PITCH)).save(data, "PNG")
    return data.getvalue()


def _self_check(reference: Image.Image, layout: Layout) -> None:
    """Wrong outlines would mean wrong records, so anything unclear is refused."""
    try:
        tabs.read_grid(reference, layout.empty_slot)
    except PanelNotOpen:
        raise CalibrationError("Open a merchant tab first", "merchant") from None
    except ReadError as error:
        raise CalibrationError(str(error), "slots") from None
    if abs(layout.pitch - tabs.PITCH) > 0.05 and tabs.has_unclear_borders(reference, layout.empty_slot):
        raise CalibrationError("This game window size is not supported yet", "borders")
