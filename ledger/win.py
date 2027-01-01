"""The only place that talks to Windows: game window, one picture per key press, mouse position, hotkeys.

Nothing here touches the game's process, sends it input or installs a hook.
"""

import ctypes
import ctypes.wintypes as wt
from collections.abc import Sequence
from dataclasses import dataclass

from PIL import Image, ImageGrab
from PySide6.QtCore import QAbstractNativeEventFilter, QCoreApplication, QObject, Signal
from PySide6.QtWidgets import QWidget

GAME_TITLE = "Path of Exile 2"
WM_HOTKEY = 0x0312
MOD_NOREPEAT = 0x4000
_MODIFIERS = {"ALT": 1, "CTRL": 2, "SHIFT": 4}
_TAKEN = {"CTRL+A", "CTRL+C", "CTRL+ALT+C", "CTRL+F", "CTRL+V", "CTRL+X", "CTRL+Z", "ALT+F4"}

_user32 = ctypes.WinDLL("user32")
_dwmapi = ctypes.WinDLL("dwmapi")
_user32.GetForegroundWindow.restype = wt.HWND
_user32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
_user32.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
_user32.ClientToScreen.argtypes = [wt.HWND, ctypes.POINTER(wt.POINT)]
_user32.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
_user32.RegisterHotKey.argtypes = [wt.HWND, ctypes.c_int, wt.UINT, wt.UINT]
_user32.UnregisterHotKey.argtypes = [wt.HWND, ctypes.c_int]


@dataclass(frozen=True)
class GameWindow:
    """The picture area of the game on the screen, in real pixels."""

    x: int
    y: int
    width: int
    height: int


def find_game() -> GameWindow | None:
    """The game window, only while it is in front."""
    handle, title = _foreground()
    if title != GAME_TITLE:
        return None
    window = _client_area(handle)
    return window if window.width > 0 and window.height > 0 else None


def capture(window: GameWindow, own: Sequence[QWidget]) -> Image.Image:
    """One picture of the game without the app's own windows, which turn transparent for that moment."""
    before = [(widget, widget.windowOpacity()) for widget in own if widget.isVisible()]
    try:
        for widget, _ in before:
            widget.setWindowOpacity(0.0)
        if before:
            _wait_for_screen()
            _wait_for_screen()
        return _grab(window)
    finally:
        for widget, opacity in before:
            widget.setWindowOpacity(opacity)


def mouse_in(window: GameWindow) -> tuple[int, int]:
    point = wt.POINT()
    _user32.GetCursorPos(ctypes.byref(point))
    return point.x - window.x, point.y - window.y


def to_screen(window: GameWindow, x: int, y: int) -> tuple[int, int]:
    return window.x + x, window.y + y


def to_logical(pixels: float, scaling: float) -> float:
    """Real pixels to the units Qt uses on a monitor with Windows display scaling."""
    return pixels / scaling


def to_physical(units: float, scaling: float) -> float:
    return units * scaling


def parse_keys(text: str) -> tuple[int, int]:
    """Modifiers and key code of a text such as F7 or Ctrl+Shift+K."""
    *modifiers, key = [part.strip() for part in text.split("+")]
    flags = [_MODIFIERS.get(m.upper()) for m in modifiers]
    if None in flags or text.upper().replace(" ", "") in _TAKEN:
        raise ValueError(f"{text} cannot be used")
    if key[:1].upper() == "F" and key[1:].isdigit() and 1 <= int(key[1:]) <= 24:
        return sum(flags), 0x6F + int(key[1:])
    if flags and len(key) == 1 and key.isascii() and key.isalnum():
        return sum(flags), ord(key.upper())
    raise ValueError(f"{text or 'No key'} cannot be used")


class Hotkeys(QObject, QAbstractNativeEventFilter):
    """Global keys that exist only while the game is in front."""

    pressed = Signal(str)
    problem = Signal(str, str)  # action and what is wrong, or an empty text when it works again

    def __init__(self, user32=_user32):
        QObject.__init__(self)
        QAbstractNativeEventFilter.__init__(self)
        self._user32 = user32
        self._keys: dict[str, str] = {}
        self.numbers: dict[str, int] = {}
        self._active = False
        self._registered: set[str] = set()
        QCoreApplication.instance().installNativeEventFilter(self)

    def bind(self, action: str, keys: str) -> bool:
        try:
            parse_keys(keys)
        except ValueError:
            return False
        was_active = self._active
        self.set_active(False)
        self._keys[action] = keys
        self.numbers.setdefault(action, len(self.numbers) + 1)
        self.set_active(was_active)
        return True

    def set_active(self, on: bool) -> None:
        if on == self._active:
            return
        self._active = on
        for action, keys in self._keys.items():
            if on:
                modifiers, key = parse_keys(keys)
                works = self._user32.RegisterHotKey(None, self.numbers[action], modifiers | MOD_NOREPEAT, key)
                if works:
                    self._registered.add(action)
                self.problem.emit(action, "" if works else f"{keys} is used by another program")
            elif action in self._registered:
                self._user32.UnregisterHotKey(None, self.numbers[action])
                self._registered.discard(action)

    def nativeEventFilter(self, kind, message):  # noqa: N802 (Qt name)
        if kind == b"windows_generic_MSG":
            received = wt.MSG.from_address(int(message))
            if received.message == WM_HOTKEY:
                action = next((a for a, n in self.numbers.items() if n == received.wParam), None)
                if action:
                    self.pressed.emit(action)
                    return True, 0
        return False, 0


def _foreground() -> tuple[int | None, str]:
    handle = _user32.GetForegroundWindow()
    title = ctypes.create_unicode_buffer(256)
    _user32.GetWindowTextW(handle, title, 256)
    return handle, title.value


def _client_area(handle: int) -> GameWindow:
    area, corner = wt.RECT(), wt.POINT(0, 0)
    _user32.GetClientRect(handle, ctypes.byref(area))
    _user32.ClientToScreen(handle, ctypes.byref(corner))
    return GameWindow(corner.x, corner.y, area.right, area.bottom)


def _grab(window: GameWindow) -> Image.Image:
    box = window.x, window.y, window.x + window.width, window.y + window.height
    return ImageGrab.grab(box, all_screens=True).convert("RGB")


def _wait_for_screen() -> None:
    """Until Windows has drawn the last change."""
    _dwmapi.DwmFlush()
