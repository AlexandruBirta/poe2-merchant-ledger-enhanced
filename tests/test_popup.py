import pytest

from ledger.history import Popup, read_popup, stats_agree
from ledger.items import canonical, parse_item

SHIELD = (
    "135% increased Armour",
    "Gain 1% of Damage as Fire Damage per 1% Chance to Block",
    "+37% to Fire Resistance",
    "+25% to Chaos Resistance",
    "+160 to Stun Threshold",
)
CUT_NAME = "Chernobog's Pillar Blacksteel Tower Shie"


def test_shield(img_c):
    p = read_popup(img_c, CUT_NAME, True, 0)
    assert canonical(p.name) == canonical("Chernobog's Pillar Blacksteel Tower Shield")
    assert stats_agree(SHIELD, p)
    assert stats_agree(SHIELD[::-1], p)  # order does not matter
    assert not stats_agree(("136% increased Armour",) + SHIELD[1:], p)
    assert not stats_agree(SHIELD[:4], p)  # popup has a stat the item lacks
    assert not stats_agree(SHIELD + ("+5 to Strength",), p)  # item has a stat the popup lacks


def test_copied_jewel_matches_its_popup(img_d, text_t):
    i = parse_item(text_t)
    assert stats_agree(i.stats, read_popup(img_d, i.name, False, 0))


def test_number_boundaries():
    p = Popup("X", ("112% increased Armour",), ("112% increased Armour",))
    assert not stats_agree(("12% increased Armour",), p)


def test_wrapped_stat():
    lines = ("Gain 1% of Damage as Fire", "Damage per 1% Chance to Block")
    assert stats_agree((SHIELD[1],), Popup("X", lines, lines))


def test_popup_line_must_be_a_whole_stat():
    popup = Popup("X", ("12% increased Armour",), ("12% increased Armour",))
    assert not stats_agree(("12% increased Armour and Evasion",), popup)


def test_no_popup(img_a):
    assert read_popup(img_a, CUT_NAME, True, 941) is None


def test_other_popup(img_c):
    assert read_popup(img_c, "Glyph Scar Sapphire", False, 0) is None


def test_same_kind_of_stat_is_added_up_by_the_game():
    shown = ("30% increased Armour", "+5 to Strength")
    copied = ("12% increased Armour", "+5 to Strength", "18% increased Armour")
    assert stats_agree(copied, Popup("X", shown, shown))
    assert not stats_agree(("12% increased Armour", "+5 to Strength", "19% increased Armour"), Popup("X", shown, shown))


def test_item_without_stats():
    assert stats_agree((), Popup("X", ("Unidentified",), ()))
    assert not stats_agree((), Popup("X", ("+5 to Strength",), ("+5 to Strength",)))


@pytest.mark.parametrize("x,y", [(200, 300), (600, 300), (650, 100), (650, 500), (900, 700)])
def test_popup_is_read_wherever_it_appears(img_a, img_c, x, y):
    img_a.paste(img_c.crop((60, 45, 940, 615)), (x, y))
    popup = read_popup(img_a, CUT_NAME, True, 941)
    assert popup and len(popup.stat_lines) == 5
