"""Draws every page of the window with example data, without opening a window.

python agents/draw_window.py [small | empty | 80 to 150]     pictures go to check-output/
"""

import os
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"  # nothing appears on the screen
os.environ.setdefault("QT_QPA_FONTDIR", "C:/Windows/Fonts")
ROOT = Path(__file__).parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from helpers import at, icon, item  # noqa: E402
from PySide6.QtCore import QSize  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402
from test_window import FakeUser32  # noqa: E402

from ledger.__main__ import App  # noqa: E402
from ledger.items import Price  # noqa: E402
from ledger.layout import Rect  # noqa: E402
from ledger.main_window import PAGES  # noqa: E402
from ledger.settings import PRICES_SIZES, Settings  # noqa: E402
from ledger.store import Data, Sale, Store, StoredItem, Tab  # noqa: E402
from ledger.theme import apply_dark  # noqa: E402

TABS = ["Solo 1", "Solo 2", "Solo 3", "Guild 1", "Guild 2"]
NAMES = ["Glyph Scar Sapphire", "Doom Loop Ruby", "Ventor's Gamble Gold Ring", "Hypnotic Star Emerald"]
PRICES = ["10 chaos", "5 divine", "3 exalted", "17 divine", "1 chaos"]
SALES = [
    ("Guild 1", "GUILD", "All stats agree"),
    ("Solo 2", "SOLO", "Name and price fit only this tab"),
    ("Guild 2", "GUILD", "Name and price fit only this tab"),
    ("HOVER", None, "Items of this name and price are in several tabs"),
    ("UNKNOWN", None, "No item of this name was recorded before the sale"),
    ("Guild 1", "GUILD", "All stats agree"),
    ("Guild 2", "GUILD", "All stats agree"),
]
PAID = 2  # the last ones


def example() -> Data:
    data = Data()
    for n, name in enumerate(TABS):
        data.tabs.append(Tab(n + 1, name, name.split()[0].upper(), at(0), name != "Solo 3", False, at(0)))
    for n in range(40):
        tab, gone = TABS[n % 5], n % 9 == 0
        copied = item(NAMES[n % 4], PRICES[n % 5], f"{n + 3}% increased Life")
        times = at(0), at(1), at(5) if gone else None
        place = n % 12, n // 12, 1, 1, icon(10)
        state = "gone" if gone else "present"
        data.items.append(
            StoredItem(
                100 + n,
                n % 5 + 1,
                tab,
                tab.split()[0].upper(),
                *place,
                copied,
                *times,
                state,
                listed_at=at(-1440 * (n % 7)),
            )
        )
    for n, (label, group, reason) in enumerate(SALES):
        amount, currency = PRICES[n % 5].split()
        price, sure = Price(Decimal(amount), f"{currency.title()} Orb"), n == 0
        seen = at(50 - n)
        data.sales.append(
            Sale(200 + n, NAMES[n % 4], False, price, False, False, seen, label, group, None, reason, sure, False)
        )
    for sale in data.sales[-PAID:]:
        sale.paid_at = at(30)
    data.sales_checked_at = at(50)
    return data


def main(mode: str) -> None:
    qt = QApplication([])
    apply_dark(qt)
    output = ROOT / "check-output"
    output.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        store = Store(Path(folder) / "data.json")
        store.data = Data() if mode == "empty" else example()
        store.save()
        if mode.isdigit():
            size = int(mode)
            Settings(window_size=size, prices_size=min(size, max(PRICES_SIZES))).save(Path(folder) / "settings.json")
        app = App(Path(folder), FakeUser32())
        app.controller.health.game_found = True
        app.window.people.setValue(3)
        app.window.resize(QSize(1360, 1040) * app.settings.window_size / 100)  # the offscreen monitor is smaller
        app.window.show()
        if mode == "small":
            app.window.resize(app.window.minimumSize())
        for page in PAGES:
            app.window.open_page(page)
            app.window.refresh()
            qt.processEvents()
            app.window.grab().save(str(output / f"window-{page.lower()}.png"))
        app.prices.open_at(Rect(0, 0, 680, 760))
        qt.processEvents()
        app.prices.grab().save(str(output / "window-prices.png"))
        app.stop()
    print(f"Drawn to {output}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
