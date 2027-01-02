import os
import re
from pathlib import Path

import pytest
from PIL import Image

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", "C:/Windows/Fonts")

REFERENCE = Path(__file__).parent.parent / "docs" / "reference"


def _image(name: str) -> Image.Image:
    with Image.open(REFERENCE / name) as picture:
        return picture.convert("RGB")


@pytest.fixture
def img_a():
    return _image("merchant-and-sales-history-2551x1438.png")


@pytest.fixture
def img_b():
    return _image("merchant-tab7-and-history-end.png")


@pytest.fixture
def img_c():
    return _image("sales-history-item-hover.png")


@pytest.fixture
def img_d():
    return _image("merchant-tab-item-hover.png")


@pytest.fixture
def img_e():
    return _image("merchant-solo7-renamed-tabs.png")


@pytest.fixture
def img_f():
    return _image("full-screen-solo7-new-order.png")


@pytest.fixture
def img_weapons():
    return _image("merchant-guild2-weapons.png")


@pytest.fixture
def img_grey_robe():
    return _image("merchant-guild2-grey-robe.png")


@pytest.fixture
def img_red_blue():
    return _image("merchant-guild1-red-beside-blue.png")


@pytest.fixture
def img_armours():
    return _image("merchant-solo3-weapons.png")


@pytest.fixture
def img_solo7(img_b, img_e):
    img_b.paste(img_e.crop((0, 0, img_e.width, 212)), (0, 0))
    return img_b


@pytest.fixture
def text_t():
    return (REFERENCE / "merchant-tab-item-copied.txt").read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def ee2_items():
    source = (REFERENCE / "exiled-exchange-2-item-samples.ts").read_text(encoding="utf-8")
    return [t.strip() for t in re.findall(r"`([^`]*)`", source) if "Item Class:" in t]


@pytest.fixture(scope="session")
def app():
    from PySide6.QtWidgets import QApplication

    from ledger.theme import apply_dark

    instance = QApplication.instance() or QApplication([])
    apply_dark(instance)
    return instance


@pytest.fixture(autouse=True)
def no_registry(tmp_path, monkeypatch):
    """The tests must never change what starts with the real Windows."""
    from PySide6.QtCore import QSettings

    from ledger import autostart

    place = str(tmp_path / "run.ini")
    monkeypatch.setattr(autostart, "_run_key", lambda: QSettings(place, QSettings.Format.IniFormat))
