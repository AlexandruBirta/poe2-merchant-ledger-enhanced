import random

import numpy as np
import pytest
from PIL import Image, ImageDraw

from ledger import tabs
from ledger.ocr import PanelNotOpen, ReadError
from ledger.tabs import (
    SAME_ICON,
    cell_at,
    icon_difference,
    parse_tab_name,
    read_grid,
    read_strip,
    read_tab,
    read_tab_list,
)


def names(strip):
    return [t.name for t in strip]


def test_strip_names(img_e):
    t = read_strip(img_e)
    assert names(t) == ["Solo 5", "Solo 6", "Solo 7", "Guild 1", "Guild 2", "Guild 3"]
    assert [x.group for x in t] == ["SOLO"] * 3 + ["GUILD"] * 3
    assert [x.selected for x in t] == [False, False, True, False, False, False]


def test_new_order(img_f):  # cut-off "lo 1" on the left is ignored
    t = read_strip(img_f)
    assert names(t) == ["Solo 2", "Solo 3", "Solo 4", "Solo 5", "Solo 6", "Solo 7"]
    assert [x.selected for x in t] == [False] * 5 + [True]
    assert abs(t[-1].x - 688) <= 2 and abs(t[-1].right - 784) <= 2


@pytest.mark.parametrize("text,colour,expected", [
    ("Solo 7", "green", ("Solo 7", "SOLO")), ("Guildl", "purple", ("Guild 1", "GUILD")),
    ("SOLO IO", "green", ("Solo 10", "SOLO")), ("Guild 3", "green", None), ("Solo", "green", None),
    ("7", "green", None), ("Dump 2", "purple", None), ("Solo 0", "green", None)])  # fmt: skip
def test_parse_tab_name(text, colour, expected):
    assert parse_tab_name(text, colour) == expected


@pytest.mark.parametrize("found", [
    ["Guild 2", "Guild 3", "Solo 1", "Solo 2", "Solo 3", "Solo 4"],
    ["Solo 1", "Solo 2", "Solo 3", "Solo 4", "Guild 1", "Guild 2"]])  # fmt: skip
def test_either_group_may_come_first(found):
    tabs.check_order(found)


@pytest.mark.parametrize("found", [["Solo 5", "Solo 8", "Solo 7"], ["Solo 5", "Solo 5"]])
def test_order_is_checked(found):
    with pytest.raises(ReadError, match="Could not read the tab names"):
        tabs.check_order(found)


def test_old_names_are_refused(img_b):
    with pytest.raises(ReadError, match="Rename this tab to Solo # or Guild #"):
        read_strip(img_b)


@pytest.mark.parametrize("image", ["img_f", "img_solo7"])
def test_full_reading(image, request):
    t = read_tab(request.getfixturevalue(image))
    assert (t.name, t.group, len(t.items)) == ("Solo 7", "SOLO", 50)


def test_guild3_grid(img_a):
    items = read_grid(img_a)
    assert len(items) == 28 and sum(i.w * i.h for i in items) == 61
    assert {(i.col, i.row) for i in items if (i.w, i.h) == (2, 2)} == {
        (0, 8), (2, 8), (4, 8), (6, 8), (8, 8), (0, 10), (2, 10), (4, 10), (6, 10), (8, 10), (10, 10)}  # fmt: skip


def test_solo7_grid(img_b):
    items = read_grid(img_b)
    assert len(items) == 50 and all((i.w, i.h) == (1, 1) for i in items)


def test_narrow_long_item_is_one_item(img_b):
    # a 12 px wide staff over three slots that hold three rings in the picture
    ImageDraw.Draw(img_b).rectangle((23 + 29, 216 + 10, 23 + 41, 216 + 200), fill=(150, 120, 90))
    items = read_grid(img_b)
    assert (0, 0, 1, 3) in {(i.col, i.row, i.w, i.h) for i in items} and len(items) == 48


def test_icons(img_b):
    icons = {(i.col, i.row): i.icon for i in read_grid(img_b)}
    assert icon_difference(icons[0, 2], icons[1, 2]) <= SAME_ICON  # two diamonds
    assert icon_difference(icons[0, 2], icons[11, 2]) > SAME_ICON  # diamond and coin


def test_cell_at():
    assert cell_at(23, 216) == (0, 0)
    assert cell_at(862, 1055) == (11, 11)
    assert cell_at(10, 300) is None and cell_at(863, 1055) is None


@pytest.mark.parametrize("box", [(200, 500, 600, 900), (300, 790, 500, 900), (400, 300, 900, 600)])
def test_covered_grid(img_a, box):
    ImageDraw.Draw(img_a).rectangle(box, fill="black")
    with pytest.raises(ReadError, match="Move the mouse off the grid"):
        read_grid(img_a)


def test_translucent_popup_over_empty_slots_is_not_empty(img_b):
    veil = Image.new("RGB", (350, 210), (4, 4, 4))
    area = (373, 706)
    under = img_b.crop((*area, area[0] + 350, area[1] + 210))
    img_b.paste(Image.blend(under, veil, 0.85), area)
    with pytest.raises(ReadError, match="Move the mouse off the grid"):
        read_grid(img_b)


def test_no_merchant():
    with pytest.raises(PanelNotOpen, match="Open a merchant tab first"):
        read_tab(Image.new("RGB", (2560, 1440)))


GUILD2 = [(col, 0, 2, 3) for col in range(0, 12, 2)] + [(col, 3, 2, 3) for col in range(2, 12, 2)]
GUILD2 += [(col, 9, 1, 3) for col in range(5)]
GUILD2_ROBE = [(col, row, 2, 3) for row in (0, 3) for col in range(0, 12, 2)] + [(col, 9, 1, 3) for col in range(6)]
GUILD1 = [(col, 0, 2, 4) for col in range(0, 12, 2)] + [(col, 4, 2, 4) for col in range(0, 8, 2)]
GUILD1 += [(col, 8, 1, 4) for col in range(6)]
SOLO3 = [(col, 0, 2, 3) for col in range(0, 12, 2)] + [(col, 3, 2, 3) for col in range(0, 8, 2)]


def shapes(items):
    return [(i.col, i.row, i.w, i.h) for i in items]


@pytest.mark.parametrize("image,name,expected", [("img_weapons", "Guild 2", GUILD2), ("img_armours", "Solo 3", SOLO3)])
def test_large_items_with_empty_corners(image, name, expected, request):
    """The game draws its grid over every item, so a corner without art looks like a slot of its own."""
    found = read_tab(request.getfixturevalue(image))
    assert (found.name, shapes(found.items)) == (name, expected)


def test_red_item_beside_a_blue_one_above_two_others(img_red_blue):
    """Two backgrounds side by side are no handle that joins the items above with those below."""
    found = read_tab(img_red_blue)
    assert (found.name, shapes(found.items)) == ("Guild 1", GUILD1)


def test_grey_art_that_hides_the_coloured_background(img_grey_robe):
    """The robe in the lower right corner leaves only 37% of a slot's edge coloured. It is no popup."""
    found = read_tab(img_grey_robe)
    assert (found.name, shapes(found.items)) == ("Guild 2", GUILD2_ROBE)


@pytest.mark.parametrize("place", [(500, 300), (700, 400), (100, 700), (-300, 250)])
def test_popup_beside_or_over_grey_art_is_refused(img_grey_robe, img_d, place):
    img_grey_robe.paste(img_d, place)
    with pytest.raises(ReadError, match="Move the mouse off the grid"):
        read_grid(img_grey_robe)


def test_dark_staff_as_bright_as_the_grid_line(img_weapons):
    """Its art does not break the line, but it goes on below it."""
    for row, clean in ((10, 5), (11, 60)):  # draw the line of a place without art over the whole slot
        x, y = 23 + 4 * 70, 216 + row * 70
        line = img_weapons.crop((x + clean, y - 2, x + clean + 1, y + 1))
        img_weapons.paste(line.resize((64, 3)), (x + 3, y - 2))
    assert shapes(read_grid(img_weapons)) == GUILD2


def test_item_shape_with_an_empty_slot_is_refused(img_weapons):
    empty = img_weapons.crop((23, 216 + 4 * 70, 23 + 70, 216 + 5 * 70))
    img_weapons.paste(empty, (23, 216))  # a corner of the first weapon
    with pytest.raises(ReadError, match="Move the mouse off the grid"):
        read_grid(img_weapons)


def test_thin_handle_on_the_line_between_two_columns(img_weapons):
    """A weapon two slots wide whose handle covers only the edges of both columns."""
    plain = img_weapons.crop((23 + 70, 216 + 140, 23 + 140, 216 + 210))  # a weapon's corner without art
    for col, row in [(col, row) for col in (8, 9) for row in range(6, 10)]:
        img_weapons.paste(plain, (23 + col * 70, 216 + row * 70))
    line = 23 + 9 * 70
    ImageDraw.Draw(img_weapons).rectangle((line - 4, 216 + 6 * 70 + 8, line + 3, 216 + 10 * 70 - 8), fill=(110, 90, 70))
    assert (8, 6, 2, 4) in shapes(read_grid(img_weapons))


def test_two_items_side_by_side_above_two_others_stay_four(img_weapons):
    plain = img_weapons.crop((23 + 70, 216 + 140, 23 + 140, 216 + 210))
    for col, row in ((8, 7), (9, 7), (8, 8), (9, 8)):
        img_weapons.paste(plain, (23 + col * 70, 216 + row * 70))
    assert {(8, 7, 1, 1), (9, 7, 1, 1), (8, 8, 1, 1), (9, 8, 1, 1)} <= set(shapes(read_grid(img_weapons)))


def test_tab_list_beside_the_grid(img_armours, img_f):
    assert read_tab_list(img_armours) == (10, 2)  # ten tabs, the third is open
    assert read_tab_list(img_f) == (0, None)


@pytest.mark.parametrize("image", ["img_grey_robe", "img_weapons", "img_armours", "img_a"])
@pytest.mark.parametrize("kind", ["popup", "dark", "darker"])
def test_popup_anywhere_is_refused_or_changes_nothing(image, kind, img_d, request):
    """An item under a popup must never be missing or look like another one, because that would be a false sale."""
    clean = request.getfixturevalue(image)
    icons = {(i.col, i.row, i.w, i.h): i.icon for i in read_grid(clean)}
    refused, chance = 0, random.Random(image + kind)
    for _ in range(25):
        screen, x, y = clean.copy(), chance.randint(-500, 750), chance.randint(-100, 950)
        if kind == "popup":
            screen.paste(img_d, (x, y))
        else:
            box = (max(x, 0), max(y, 0), min(x + 600, screen.width), min(y + 400, screen.height))
            under = screen.crop(box)
            screen.paste(
                Image.blend(under, Image.new("RGB", under.size, (4, 4, 4)), 0.8 if kind == "dark" else 0.95), box
            )
        try:
            found = read_grid(screen)
        except ReadError:
            refused += 1
            continue
        assert {(i.col, i.row, i.w, i.h) for i in found} == set(icons), (x, y)
        assert all(icon_difference(i.icon, icons[i.col, i.row, i.w, i.h]) <= SAME_ICON for i in found), (x, y)
    assert refused >= 20


@pytest.mark.parametrize("coloured,light,is_item", [
    (0.45, 20, True), (0.35, 20, False), (0.35, 60, True),
    (0.25, 60, True), (0.15, 60, False), (0.0, 60, False)])  # fmt: skip
def test_limits_between_grey_art_and_a_popup(coloured, light, is_item):
    """Dark grey around too little colour is a popup, lighter grey is art, and without colour nothing is an item."""
    pixels = np.zeros((1070, 880, 3), dtype=int)
    slot = pixels[216:286, 23:93]
    slot[:] = light
    ring = [(y, x) for y in range(3, 67) for x in range(3, 67) if min(y, x) < 6 or max(y, x) > 63]
    for n, (y, x) in enumerate(ring):
        slot[y, x] = (60, 0, 0) if n < coloured * len(ring) else (light, light, light)
    if is_item:
        assert tabs._is_used(pixels, 0, 0, tabs.empty_picture(None))
    else:
        with pytest.raises(ReadError, match="Move the mouse off the grid"):
            tabs._is_used(pixels, 0, 0, tabs.empty_picture(None))


def item_pictures(request):
    """Real items with the grid lines at their left and top, as the game draws them."""
    for image, places in (
        ("img_weapons", GUILD2), ("img_armours", SOLO3), ("img_grey_robe", GUILD2_ROBE), ("img_red_blue", GUILD1),
        ("img_b", [(col, row, 1, 1) for row in range(4) for col in range(8)]),
    ):  # fmt: skip
        picture = request.getfixturevalue(image)
        for col, row, w, h in places:
            x, y = 21 + col * 70, 214 + row * 70
            # The first column and row stand at the border of the grid, which is no normal line.
            skip_x, skip_y = 2 * (col == 0), 2 * (row == 0)
            yield w, h, skip_x, skip_y, picture.crop((x + skip_x, y + skip_y, x + w * 70, y + h * 70))


@pytest.mark.parametrize("seed", range(8))
def test_any_arrangement_of_real_items(request, img_grey_robe, seed):
    """Packed tightly, every item must keep its own outline, whatever stands beside, above or below it."""
    chance, pictures = random.Random(seed), list(item_pictures(request))
    empty = img_grey_robe.crop((21 + 6 * 70, 214 + 7 * 70, 21 + 7 * 70, 214 + 8 * 70))
    for col in range(12):
        for row in range(12):
            img_grey_robe.paste(empty, (21 + col * 70, 214 + row * 70))
    for _ in range(6):
        screen, taken, expected = img_grey_robe.copy(), set(), []
        for w, h, skip_x, skip_y, picture in chance.choices(pictures, k=70):
            col, row = chance.randint(0, 12 - w), chance.randint(0, 12 - h)
            slots = {(col + x, row + y) for x in range(w) for y in range(h)}
            if not slots & taken:
                taken |= slots
                expected.append((col, row, w, h))
                screen.paste(picture, (21 + col * 70 + skip_x, 214 + row * 70 + skip_y))
        assert sorted(shapes(read_grid(screen))) == sorted(expected)


def test_art_on_both_sides_of_the_line_is_no_handle(img_weapons):
    """Four items meet at one corner, and their art ends right beside the line between them without covering it."""
    plain = img_weapons.crop((23 + 70, 216 + 140, 23 + 140, 216 + 210))
    four = [(8, 7), (9, 7), (8, 8), (9, 8)]
    for col, row in four:
        img_weapons.paste(plain, (23 + col * 70, 216 + row * 70))
    x, y = 23 + 9 * 70, 216 + 8 * 70
    for rows in ((y - 20, y - 3), (y + 2, y + 20)):
        for columns in ((x - 5, x - 3), (x + 1, x + 2)):
            ImageDraw.Draw(img_weapons).rectangle((columns[0], rows[0], columns[1], rows[1]), fill=(110, 90, 70))
    assert {(col, row, 1, 1) for col, row in four} <= set(shapes(read_grid(img_weapons)))
