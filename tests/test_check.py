from helpers import full_screen
from PIL import Image, ImageChops

from ledger.check import report


def test_report_of_a_full_screen(img_f):
    window = full_screen(img_f)
    lines, drawn = report(window)
    text = "\n".join(lines)
    assert "grid at 23.0, 216.0, slot 70.00" in text
    assert "Solo 7: 50 items" in text and "Solo 2, Solo 3" in text
    assert "11 sales" in text and "Glyph Scar Sapphire | 10 Chaos Orb".lower() in text.lower()
    assert ImageChops.difference(window, drawn).getbbox()


def test_report_names_what_is_missing():
    text = "\n".join(report(Image.new("RGB", (2560, 1440)))[0])
    assert "Open a merchant tab first" in text and "Open Sales History first" in text
