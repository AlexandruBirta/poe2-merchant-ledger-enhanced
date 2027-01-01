from types import SimpleNamespace

import pytest
from helpers import full_screen
from PIL import Image, ImageChops
from PySide6.QtCore import QObject, QTimer, Signal

from ledger import check, win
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


@pytest.fixture
def live(app, monkeypatch, tmp_path, img_f):
    """The check program with a game that is only a picture. `during` is what happens while it runs."""

    class Keys(QObject):
        pressed, problem = Signal(str), Signal(str, str)
        active = None

        def bind(self, action, keys):
            self.bound = action, keys

        def set_active(self, on):
            self.active = on

    world = SimpleNamespace(keys=Keys(), game=win.GameWindow(0, 0, 2560, 1440), captures=0, timers=[])

    def capture(_window, _own):
        world.captures += 1
        return full_screen(img_f)

    def timer():
        world.timers.append(QTimer())
        return world.timers[-1]

    def run(during):
        monkeypatch.setattr(check, "QApplication", lambda _: SimpleNamespace(exec=lambda: during() or 0))
        return check.main()

    monkeypatch.setattr(check, "OUTPUT", tmp_path / "check-output")
    monkeypatch.setattr(check, "QTimer", timer)
    monkeypatch.setattr(win, "Hotkeys", lambda: world.keys)
    monkeypatch.setattr(win, "find_game", lambda: world.game)
    monkeypatch.setattr(win, "capture", capture)
    world.run = run
    return world


def test_one_key_press_saves_one_reading(live, tmp_path, capsys):
    def during():
        live.timers[0].timeout.emit()
        assert live.keys.active is True and live.captures == 0  # looking for the game reads nothing
        live.keys.pressed.emit("check")

    assert live.run(during) == 0
    assert live.keys.bound == ("check", "F7") and live.captures == 1
    saved = sorted(p.name.split("-", 3)[-1] for p in (tmp_path / "check-output").iterdir())
    assert len(saved) == 3 and "Solo 7" in capsys.readouterr().out


def test_without_the_game_nothing_is_read(live, tmp_path):
    def during():
        live.game = None
        live.timers[0].timeout.emit()
        live.keys.pressed.emit("check")

    live.run(during)
    assert live.keys.active is False and live.captures == 0 and not (tmp_path / "check-output").exists()
