"""Draws the icon for shortcuts and an .exe: the L and green mark of `tray.app_icon`, with more detail where it fits.

python agents/draw_icon.py     writes ledger/assets/app.ico
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from ledger.theme import GREEN, PANEL, YELLOW  # noqa: E402

SIZES = [16, 20, 24, 32, 40, 48, 64, 128, 256]
SMALL = 32  # up to here, only the L and the green mark can be seen
SCALE = 1024  # drawn large and shrunk, for smooth edges
TOP, EDGE, LINES, DEEP_GOLD = "#2C313C", "#8A6D24", "#414957", "#C98A1B"


def fade(top: str, bottom: str) -> Image.Image:
    mask = Image.linear_gradient("L").resize((SCALE, SCALE))
    return Image.composite(Image.new("RGB", mask.size, bottom), Image.new("RGB", mask.size, top), mask)


def draw(size: int) -> Image.Image:
    small = size <= SMALL
    edge = (0, 0, 1023, 1023) if small else (24, 24, 1000, 1000)  # small: the border fills whole pixels
    picture = Image.new("RGBA", (SCALE, SCALE))
    tile, letter = Image.new("L", picture.size), Image.new("L", picture.size)
    ImageDraw.Draw(tile).rounded_rectangle(edge, 210, fill=255)
    picture.paste(fade(TOP, PANEL), mask=tile)
    pen = ImageDraw.Draw(picture)
    pen.rounded_rectangle(edge, 210, outline=EDGE, width=SCALE // size if small else 26)
    if small:
        upright, foot, mark = (250, 190, 420, 800), (250, 640, 690, 800), (560, 530, 920, 890)
    else:
        for y, end in (300, 800), (430, 800), (560, 595):  # the rows of a ledger page
            pen.rounded_rectangle((520, y - 17, end, y + 17), 17, fill=LINES)
        upright, foot, mark = (250, 220, 390, 790), (250, 655, 660, 790), (580, 570, 880, 870)
    for part in (upright, foot):
        ImageDraw.Draw(letter).rounded_rectangle(part, 26, fill=255)
    picture.paste(fade(YELLOW, DEEP_GOLD), mask=letter)
    gap = 50 if small else 36
    left, top, right, bottom = mark
    ring = Image.new("L", picture.size)
    ImageDraw.Draw(ring).ellipse((left - gap, top - gap, right + gap, bottom + gap), fill=255)
    picture.paste(fade(TOP, PANEL), mask=ring)
    pen.ellipse(mark, fill=GREEN)
    if not small:
        pen.line([(655, 725), (710, 780), (808, 668)], fill="white", width=44, joint="curve")
        for x, y in ((655, 725), (808, 668)):
            pen.ellipse((x - 22, y - 22, x + 22, y + 22), fill="white")
    return picture.resize((size, size), Image.Resampling.LANCZOS)


if __name__ == "__main__":
    *rest, largest = [draw(size) for size in SIZES]
    target = ROOT / "ledger" / "assets" / "app.ico"
    largest.save(target, sizes=[(size, size) for size in SIZES], append_images=rest)
    print(f"Drawn to {target}")
