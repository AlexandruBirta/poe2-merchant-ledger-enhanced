"""Small builders shared by the logic tests."""

import io
from datetime import datetime, timedelta

from PIL import Image

from ledger.items import parse_item
from ledger.tabs import GridItem, StripTab, TabReading

T0 = datetime(2027, 1, 1, 12, 0).astimezone()


def at(minutes):
    return T0 + timedelta(minutes=minutes)


def full_screen(image):
    """The reference screenshots were cut by hand. This puts one on a whole 2560x1440 screen."""
    screen = Image.new("RGB", (2560, 1440))
    screen.paste(image)
    return screen


def icon(shade):
    data = io.BytesIO()
    Image.new("RGB", (32, 32), (shade, shade, 90)).save(data, "PNG")
    return data.getvalue()


def item(name="Glyph Scar Sapphire", price="10 chaos", stat="12% increased Life", kind="Jewels"):
    note = f"\n--------\nNote: ~b/o {price}" if price else ""
    first, base = name.rsplit(" ", 1)
    heading = '{ Prefix Modifier "X" (Tier: 1) }'
    head = f"Item Class: {kind}\nRarity: Rare\n{first}\n{base}"
    return parse_item(f"{head}\n--------\nItem Level: 80\n--------\n{heading}\n{stat}{note}")


def cell(col, row=0, shade=10, w=1, h=1):
    return GridItem(col, row, w, h, icon(shade))


def reading(name, *items, strip=()):
    group = name.split()[0].upper()
    strip = strip or (name,)
    tabs = tuple(StripTab(n, n.split()[0].upper(), 60 + 112 * k, 160 + 112 * k, n == name) for k, n in enumerate(strip))
    return TabReading(name, group, tuple(items), tabs)
