import ctypes

import pytest
from PIL import Image
from PySide6.QtWidgets import QWidget

from ledger import win
from ledger.win import GameWindow, Hotkeys, capture, find_game, parse_keys, to_screen


@pytest.fixture(scope="module", autouse=True)
def app():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


class FakeUser32:
    def __init__(self, taken=()):
        self.taken, self.registered, self.calls = set(taken), {}, []

    def RegisterHotKey(self, _window, number, modifiers, key):  # noqa: N802
        self.calls.append((number, modifiers, key))
        if key in self.taken:
            return 0
        self.registered[number] = (modifiers, key)
        return 1

    def UnregisterHotKey(self, _window, number):  # noqa: N802
        return int(self.registered.pop(number, None) is not None)


@pytest.mark.parametrize("scaling", [1.0, 1.25, 1.5])
def test_real_pixels_to_logical_units(scaling):
    assert win.to_logical(300 * scaling, scaling) == 300


def test_to_screen_adds_the_window_position():
    assert to_screen(GameWindow(2560, 10, 2560, 1440), 5, 6) == (2565, 16)


def test_no_game_in_front(monkeypatch):
    monkeypatch.setattr(win, "_foreground", lambda: (1, "Notepad"))
    assert find_game() is None


@pytest.mark.parametrize("title,found", [("Path of Exile 2", True), ("Path of Exile 2 - Wiki", False)])
def test_game_is_found_by_its_exact_title(monkeypatch, title, found):
    monkeypatch.setattr(win, "_foreground", lambda: (1, title))
    monkeypatch.setattr(win, "_client_area", lambda _: GameWindow(0, 0, 2560, 1440))
    assert (find_game() is not None) == found


def test_minimized_game_is_not_in_front(monkeypatch):
    monkeypatch.setattr(win, "_foreground", lambda: (1, "Path of Exile 2"))
    monkeypatch.setattr(win, "_client_area", lambda _: GameWindow(0, 0, 0, 0))
    assert find_game() is None


@pytest.mark.parametrize("text,expected", [
    ("F7", (0, 0x76)), ("F12", (0, 0x7B)), ("Ctrl+Shift+F3", (6, 0x72)), ("Alt+K", (1, 0x4B))])  # fmt: skip
def test_parse_keys(text, expected):
    assert parse_keys(text) == expected


@pytest.mark.parametrize("text", ["", "K", "Ctrl", "Banana", "Ctrl+C", "F99"])
def test_unusable_keys_are_refused(text):
    with pytest.raises(ValueError):
        parse_keys(text)


def test_held_key_is_one_press_and_keys_follow_the_game():
    fake = FakeUser32()
    keys = Hotkeys(fake)
    assert keys.bind("check", "F7") and fake.registered == {}
    keys.set_active(True)
    assert list(fake.registered.values()) == [(win.MOD_NOREPEAT, 0x76)]
    keys.set_active(False)
    assert fake.registered == {}


def test_taken_key_is_reported():
    keys = Hotkeys(FakeUser32(taken=[0x76]))
    problems = []
    keys.problem.connect(lambda action, text: problems.append((action, text)))
    keys.bind("check", "F7")
    keys.set_active(True)
    assert problems == [("check", "F7 is used by another program")]


def test_key_press_sends_its_action():
    keys = Hotkeys(FakeUser32())
    keys.bind("check", "F7"), keys.bind("prices", "F11")
    pressed = []
    keys.pressed.connect(pressed.append)
    for number in keys.numbers.values():
        message = ctypes.wintypes.MSG(message=win.WM_HOTKEY, wParam=number)
        keys.nativeEventFilter(b"windows_generic_MSG", ctypes.addressof(message))
    assert pressed == ["check", "prices"]


class Recorded(QWidget):
    def __init__(self, log, name, shown=True):
        super().__init__()
        self._log, self._name, self._shown = log, name, shown

    def isVisible(self):  # noqa: N802
        return self._shown

    def setWindowOpacity(self, value):  # noqa: N802
        self._log.append((self._name, value))

    def windowOpacity(self):  # noqa: N802
        return 0.9


@pytest.mark.parametrize("fails", [False, True])
def test_capture_never_shows_own_windows(monkeypatch, fails):
    log = []

    def grab(window):
        log.append("grab")
        if fails:
            raise OSError("no picture")
        return Image.new("RGB", (window.width, window.height))

    monkeypatch.setattr(win, "_grab", grab)
    monkeypatch.setattr(win, "_wait_for_screen", lambda: log.append("flush"))
    own = [Recorded(log, "bar"), Recorded(log, "hidden", shown=False)]
    if fails:
        with pytest.raises(OSError):
            capture(GameWindow(0, 0, 20, 10), own)
    else:
        assert capture(GameWindow(0, 0, 20, 10), own).size == (20, 10)
    assert log == [("bar", 0.0), "flush", "flush", "grab", ("bar", 0.9)]


@pytest.mark.parametrize("text", ["ctrl+c", "Alt+F4", "alt+f4", "Ctrl+Alt+c"])
def test_keys_with_a_fixed_meaning_are_refused(text):
    with pytest.raises(ValueError):
        parse_keys(text)


def test_key_that_is_unknown_to_the_app_is_left_to_others():
    keys = Hotkeys(FakeUser32())
    keys.bind("check", "F7")
    pressed = []
    keys.pressed.connect(pressed.append)
    for message in (
        ctypes.wintypes.MSG(message=win.WM_HOTKEY, wParam=99),
        ctypes.wintypes.MSG(message=0x0100, wParam=1),
    ):
        assert keys.nativeEventFilter(b"windows_generic_MSG", ctypes.addressof(message)) == (False, 0)
    assert keys.nativeEventFilter(b"other", 0) == (False, 0) and pressed == []


def test_changed_key_is_given_back_to_windows():
    fake = FakeUser32()
    keys = Hotkeys(fake)
    keys.bind("check", "F7")
    keys.set_active(True)
    keys.bind("check", "F4")
    assert list(fake.registered.values()) == [(win.MOD_NOREPEAT, 0x73)]
    assert not keys.bind("check", "Banana") and len(fake.registered) == 1
    keys.set_active(False)
    assert fake.registered == {}


def test_picture_is_only_of_the_game_window(monkeypatch):
    """Nothing else on the screens may be read, also on a second monitor."""
    boxes = []
    monkeypatch.setattr(win.ImageGrab, "grab", lambda box, all_screens: boxes.append(box) or Image.new("RGBA", (9, 9)))
    monkeypatch.setattr(win, "_wait_for_screen", lambda: None)
    assert capture(GameWindow(2560, 10, 1920, 1080), []).mode == "RGB"
    assert boxes == [(2560, 10, 4480, 1090)]
