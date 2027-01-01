from decimal import Decimal

import pytest
from PIL import Image, ImageDraw, ImageFont

from ledger.history import _amount, read_history
from ledger.items import Price, canonical
from ledger.ocr import PanelNotOpen, ReadError

NAMES_A = ["Cremating Amethyst Ring of the Bear", "Flaring Amethyst Ring of the Tempest", "Ventor's Gamble Gold Ring",
  "Armageddon Bliss Sapphire", "Glyph Scar Sapphire", "Surefooted Sigil Jade Amulet", "Greymake Brimmed Helm",
  "Infernal Chiming Staff of Vanquishing", "Bramble Shard Emerald", "Chernobog's Pillar Blacksteel Tower Shie",
  "Hypnotic Star Emerald"]  # fmt: skip
PRICES_A = [(3, "Chaos Orb"), (1, "Divine Orb"), (5, "Exalted Orb"), (17, "Divine Orb"), (10, "Chaos Orb"),
  (1, "Chaos Orb"), (5, "Chaos Orb"), (6, "Exalted Orb"), (5, "Divine Orb"), (4, "Chaos Orb"),
  (10, "Chaos Orb")]  # fmt: skip
NAMES_B = ["Bolting Ruby Ring of the Narwhal", "Rotund Amber Amulet of the Despot", "Consistent Primed Quiver of Ease",
  "Heavy Belt", "Cheetah's Tasalian Greaves of Titanium S", "Blueflame Bracers Goldcast Cuffs",
  "Overpowering Storm Dagger of the Cha", "Blackheart Iron Ring", "Stout Gold Amulet of Havoc",
  "Prospero's Coin - Polish That Gear", "Slivertongue Zealot Bow"]  # fmt: skip
PRICES_B = [(15, "Exalted Orb"), (1, "Chaos Orb"), (5, "Exalted Orb"), (32, "Exalted Orb"), (5, "Exalted Orb"),
  (2, "Exalted Orb"), (2, "Exalted Orb"), (3, "Exalted Orb"), (2, "Exalted Orb"), (1, "Chaos Orb"),
  (1, "Chaos Orb")]  # fmt: skip


def names(page):
    return [canonical(r.name) for r in page.rows]


def expected(texts):
    return [canonical(n) for n in texts]


@pytest.mark.parametrize("image,texts,prices", [
    ("img_a", NAMES_A, PRICES_A), ("img_b", NAMES_B, PRICES_B), ("img_f", NAMES_A, PRICES_A)])  # fmt: skip
def test_rows(image, texts, prices, request):
    page = read_history(request.getfixturevalue(image))
    assert names(page) == expected(texts)
    assert [(r.price.amount, r.price.currency) for r in page.rows] == [(Decimal(n), c) for n, c in prices]
    assert page.filtered is False


def test_scrollbar(img_a, img_b):
    top, end = read_history(img_a), read_history(img_b)
    assert (top.at_top, top.at_end) == (True, False) and abs(top.offset) <= 1
    assert (end.at_top, end.at_end) == (False, True) and 80 <= end.offset <= 105


def test_short_list_without_scrollbar(img_a):
    ImageDraw.Draw(img_a).rectangle((1546, 88, 1560, 1149), fill="black")
    page = read_history(img_a)
    assert page.at_top and page.at_end


def test_cut_names(img_a, img_b):
    assert [n for n, r in enumerate(read_history(img_a).rows, 1) if r.maybe_cut] == [
        8,
        10,
    ]  # the 8th ends where names are cut
    assert [n for n, r in enumerate(read_history(img_b).rows, 1) if r.maybe_cut] == [5, 7]


def test_row_positions(img_a):
    first = read_history(img_a).rows[0]
    assert 98 <= first.y <= 108 and 138 <= first.price_y <= 148 and 1440 <= first.name_right <= 1452


def scroll(image, by):
    """The same list, endless and scrolled down. Ten rows are 936 px high."""
    ten_rows = image.crop((903, 80, 1523, 1016))
    endless = Image.new("RGB", (620, 3 * 936))
    for n in range(3):
        endless.paste(ten_rows, (0, n * 936))
    image.paste(endless.crop((0, by, 620, by + 1075)), (903, 80))


@pytest.mark.parametrize("image,texts,prices", [("img_a", NAMES_A, PRICES_A), ("img_b", NAMES_B, PRICES_B)])
@pytest.mark.parametrize("by", [0, 9, 18, 27, 36, 45, 54, 63, 72, 81, 90])
def test_scrolled_to_any_position(image, texts, prices, by, request):
    window = request.getfixturevalue(image)
    scroll(window, by)
    page = read_history(window)
    first = 0 if by <= 18 else 1
    assert len(page.rows) >= 10
    assert names(page) == expected((texts[:10] * 2)[first : first + len(page.rows)])
    assert [(r.price.amount, r.price.currency) for r in page.rows] == (prices[:10] * 2)[first : first + len(page.rows)]


@pytest.mark.parametrize("top", [300, 620, 60])
def test_popup_over_list_is_refused(img_a, top):
    ImageDraw.Draw(img_a).rectangle((900, top, 1500, top + 560), fill="black")
    with pytest.raises(ReadError, match="Move the mouse off the list"):
        read_history(img_a)


def test_search_text_marks_filtered(img_a):
    ImageDraw.Draw(img_a).rectangle((1115, 1166, 1390, 1194), fill="black")
    assert read_history(img_a).filtered is True


def test_no_history_panel():
    with pytest.raises(PanelNotOpen, match="Open Sales History first"):
        read_history(Image.new("RGB", (2551, 1438)))


def test_damaged_currency_name_is_not_a_price(img_a):
    """Seen in a live test: "Chaos Orb" was once read as "Aoc N" and stored like that."""
    row = next(r for r in read_history(img_a).rows if r.name.startswith("GLYPH"))
    for right in (1094, 1106, 1120, 1135):
        damaged = img_a.copy()
        ImageDraw.Draw(damaged).rectangle((1074, row.price_y - 8, right, row.price_y + 26), fill=(12, 12, 12))
        price = next(r for r in read_history(damaged).rows if r.name == row.name).price
        assert price is None or price == row.price


@pytest.mark.parametrize("font", ["georgia", "times"])
@pytest.mark.parametrize("name", ["Orb of Alchemy", "Regal Orb", "Mirror of Kalandra", "Greater Chaos Orb"])
def test_rare_currency_is_read(img_a, name, font):
    row = next(r for r in read_history(img_a).rows if r.name.startswith("GLYPH"))
    draw = ImageDraw.Draw(img_a)
    draw.rectangle((1074, row.price_y - 8, 1400, row.price_y + 26), fill=(12, 12, 12))
    letters = ImageFont.truetype(f"C:/Windows/Fonts/{font}.ttf", 23)
    draw.text((1077, row.price_y - 5), name.upper(), font=letters, fill=(200, 200, 200))
    price = next(r for r in read_history(img_a).rows if r.name == row.name).price
    assert price == Price(Decimal(10), name)


@pytest.mark.parametrize("text,amount", [
    ("10x", 10), ("For: 5x", 5), ("1Ox", 10), ("1 0x", 10), ("1,250x", 1250), ("12,345x", 12345),
    ("2.5x", None), ("1S5x", None), ("1,25x", None), ("0x", None), ("x", None),
])  # fmt: skip
def test_amount_is_read_whole_or_not_at_all(text, amount):
    assert _amount(text) == amount


def test_nearly_at_the_top_is_not_the_top(img_a):
    """The handle has hardly moved, but the newest row is already half out of view."""
    assert read_history(img_a).at_top
    scroll(img_a, 27)
    assert not read_history(img_a).at_top
