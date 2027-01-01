import io

import numpy as np
import pytest
from helpers import full_screen
from PIL import Image, ImageChops, ImageDraw

from ledger import layout as L
from ledger.layout import (
    BAR_AREA,
    PRICES_AREA,
    CalibrationError,
    Layout,
    Rect,
    bar_rect,
    calibrate,
    covers,
    expected_layout,
    prices_rect,
    still_fits,
    to_reference,
    to_window,
)  # fmt: skip
from ledger.tabs import read_grid

SCREEN = Rect(0, 0, 2560, 1440)


def resized(image, factor):
    return image.resize((round(image.width * factor), round(image.height * factor)), Image.Resampling.LANCZOS)


@pytest.mark.parametrize("image", ["img_solo7", "img_a", "img_f"])
def test_calibrates_user_screen(image, request):
    found = calibrate(full_screen(request.getfixturevalue(image)))
    assert abs(found.grid_x - 23) <= 0.5 and abs(found.grid_y - 216) <= 0.5 and abs(found.pitch - 70) <= 0.05


def test_reference_size_is_not_resampled(img_solo7):
    window = full_screen(img_solo7)
    assert to_reference(window, calibrate(window)) is window


def test_shifted_interface(img_a):
    moved = ImageChops.offset(img_a, 7, 5)
    found = calibrate(moved)
    assert abs(found.grid_x - 30) <= 0.5 and abs(found.grid_y - 221) <= 0.5
    assert len(read_grid(to_reference(moved, found), found.empty_slot)) == 28


def test_still_fits_notices_a_shift(img_a):
    found = calibrate(img_a)
    assert still_fits(img_a, found)
    assert not still_fits(ImageChops.offset(img_a, 7, 5), found)
    assert still_fits(Image.new("RGB", img_a.size), found)  # merchant closed: nothing speaks against it


@pytest.mark.parametrize("height", [1080, 1440, 2160])
def test_round_trip_within_one_pixel(height):
    at = expected_layout(round(height * 16 / 9), height)
    scale = at.pitch / 70
    for x, y in ((23, 216), (863, 1056), (1513, 952)):
        wx, wy = to_window(at, x, y)
        assert abs(wx - x * height / 1440) <= 1 and abs(wy - y * height / 1440) <= 1
        rx, ry = L.from_window(at, wx, wy)
        assert abs(rx - x) <= 1 / scale and abs(ry - y) <= 1 / scale


@pytest.mark.parametrize("factor", [0.751, 1.502])
def test_resized_screen(img_a, factor):
    window = resized(img_a, factor)
    try:
        found = calibrate(window)
    except CalibrationError:
        return
    assert len(read_grid(to_reference(window, found), found.empty_slot)) == 28


def test_no_empty_slot_uses_bundled_picture(img_a):
    item = img_a.crop((23 + 11 * 70, 216 + 9 * 70, 23 + 12 * 70, 216 + 10 * 70))
    full = img_a.copy()
    filled = Image.new("RGB", (840, 840))
    occupied = img_a.crop((23 + 10 * 70, 216 + 10 * 70, 23 + 12 * 70, 216 + 12 * 70))
    for x in range(6):
        for y in range(6):
            filled.paste(occupied, (x * 140, y * 140))
    full.paste(filled, (23, 216))
    assert item.size == (70, 70)
    with Image.open(L.EMPTY_SLOT) as bundled, Image.open(io.BytesIO(calibrate(full).empty_slot)) as used:
        assert np.array_equal(np.asarray(bundled.convert("RGB")), np.asarray(used.convert("RGB")))


def test_no_merchant_open(img_a):
    ImageDraw.Draw(img_a).rectangle((0, 0, 880, 1100), fill="black")
    with pytest.raises(CalibrationError, match="Open a merchant tab") as error:
        calibrate(img_a)
    assert error.value.step == "merchant"


def test_covered_grid_cannot_be_calibrated(img_a):
    ImageDraw.Draw(img_a).rectangle((300, 500, 700, 900), fill="black")
    with pytest.raises(CalibrationError, match="Move the mouse off the grid"):
        calibrate(img_a)


def test_manual_corners(img_a):
    found = calibrate(img_a, (23, 216, 863, 1056))
    assert (found.grid_x, found.grid_y, found.pitch) == (23, 216, 70)


@pytest.mark.parametrize("image", ["img_a", "img_b", "img_f"])
def test_bar_area_is_free(image, request):
    x, y, w, h = vars(BAR_AREA).values()
    area = np.asarray(request.getfixturevalue(image).crop((x, y, x + w, y + h)), dtype=int)
    assert area.sum(axis=2).max() <= 120


@pytest.mark.parametrize("scale", range(70, 201, 10))
def test_bar_fits_its_area(scale):
    bar = bar_rect(expected_layout(2560, 1440), scale)
    assert BAR_AREA.x <= bar.x and bar.x + bar.w <= BAR_AREA.x + BAR_AREA.w
    assert BAR_AREA.y <= bar.y and bar.y + bar.h <= BAR_AREA.y + BAR_AREA.h


def test_prices_open_on_game_monitor():
    assert prices_rect(SCREEN, SCREEN) == Rect(890, 130, 680, 1020)
    assert prices_rect(Rect(2560, 0, 2560, 1440), SCREEN) == Rect(3450, 130, 680, 1020)
    assert prices_rect(Rect(0, 0, 1920, 1080), SCREEN) == Rect(668, 98, 510, 765)


def test_prices_without_game():
    assert prices_rect(None, SCREEN) == Rect(940, 210, 680, 1020)


def test_covers():
    default, elsewhere = prices_rect(SCREEN, SCREEN), Rect(3000, 130, 680, 1020)
    assert covers(default, SCREEN, L.HISTORY_AREA) and not covers(default, SCREEN, L.GRID_AREA)
    assert not covers(elsewhere, SCREEN, L.HISTORY_AREA)
    assert PRICES_AREA == Rect(890, 130, 680, 1020)


def test_expected_layout():
    assert expected_layout(2560, 1440) == Layout(2560, 1440, 23, 216, 70, L.EMPTY_SLOT.read_bytes())
