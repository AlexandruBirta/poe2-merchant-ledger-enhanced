import time
from decimal import Decimal

import pytest

from ledger.items import ItemTextError, Price, canonical, parse_item, same_item


def test_rare_jewel(text_t):
    i = parse_item(text_t)
    assert i.item_class == "Jewels"
    assert i.name == "Pandemonium Sliver Emerald"
    assert i.stats == (
        "12% increased Impale Magnitude",
        "11% increased Magnitude of Poison you inflict",
        "9% increased Life Recovery from Flasks",
        "12% increased Charm Effect Duration",
    )
    assert i.price == Price(Decimal(4), "Chaos Orb")


def test_windows_line_ends(text_t):
    assert parse_item(text_t.replace("\n", "\r\n")) == parse_item(text_t)


@pytest.mark.parametrize("note", ["~b/o 1/2 divine", "~price 4 chaos", "~b/o 4 mystery", ""])
def test_unknown_price_forms_give_no_price(text_t, note):
    assert parse_item(text_t.replace("~b/o 4 chaos", note)).price is None


def test_missing_note_gives_no_price(text_t):
    assert parse_item(text_t.replace("Note: ~b/o 4 chaos", "")).price is None


@pytest.mark.parametrize("text", ["", "hello guild", "Item Class: Jewels"])
def test_not_an_item(text):
    with pytest.raises(ItemTextError):
        parse_item(text)


def test_modifiable_item_without_modifier_headings_is_refused(text_t):
    plain = "\n".join(line for line in text_t.splitlines() if not line.startswith("{"))
    with pytest.raises(ItemTextError, match="modifier"):
        parse_item(plain)


def test_all_samples_are_accepted(ee2_items):
    assert len(ee2_items) == 31
    for text in ee2_items:
        item = parse_item(text)
        assert all(s and "(" not in s for s in item.stats)


def test_unidentified_item(ee2_items):
    i = parse_item(next(t for t in ee2_items if "Dunerunner Sandals" in t))
    assert (i.name, i.stats) == ("Dunerunner Sandals", ())


def test_rune_and_enchant_stats_without_heading(ee2_items):
    stats = {s for t in ee2_items for s in parse_item(t).stats}
    assert {"Bow Attacks fire an additional Arrow", "Allocates Cooked", "Legacy of Gold"} <= stats


def test_same_item_ignores_price_only(text_t):
    a = parse_item(text_t)
    assert same_item(a, parse_item(text_t.replace("4 chaos", "9 divine")))
    other = text_t.replace("12(8-12)% increased Impale", "11(8-12)% increased Impale")
    assert not same_item(a, parse_item(other))


def test_canonical_absorbs_reader_mistakes():
    assert canonical("IOX Chaos Orb") == canonical("10x CHAOS ORB")
    assert canonical("Ventor's Gamble") == canonical("VENTOR\u2019S GAMBLE")
    assert canonical("12% Life") != canonical("13% Life")


def test_endless_number_is_read_quickly():
    text = f"Item Class: Jewels\nRarity: Rare\nA\nB\n--------\n{{ Prefix Modifier }}\n{'1' * 19_000}"
    start = time.perf_counter()
    parse_item(text)
    assert time.perf_counter() - start < 0.5


def test_text_cut_off_anywhere_is_an_item_or_refused(text_t, ee2_items):
    """A copy can be incomplete. Whatever arrives, the app gives an item or a message, never another error."""
    for text in (text_t, *ee2_items[:12]):
        for end in range(0, len(text), 3):
            for part in (text[:end], text[end:], text[:end] + text[end + 20 :]):
                try:
                    assert parse_item(part).name
                except ItemTextError as error:
                    assert str(error)
