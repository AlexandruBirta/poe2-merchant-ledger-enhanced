"""The app must never gain code for network, game memory, hooks or simulated input."""

import ast
import re
from pathlib import Path

import pytest

SOURCES = sorted((Path(__file__).parent.parent / "ledger").rglob("*.py"))
MODULES = {
    "socket", "http", "urllib", "requests", "httpx", "aiohttp", "ssl", "ftplib",
    "pyautogui", "pynput", "keyboard", "mouse", "pymem", "subprocess",
}  # fmt: skip
FUNCTIONS = {
    "SendInput", "keybd_event", "mouse_event", "SetCursorPos", "PostMessage", "SendMessage", "SetWindowsHookEx",
    "OpenProcess", "ReadProcessMemory", "WriteProcessMemory", "CreateRemoteThread", "SetWindowDisplayAffinity",
}  # fmt: skip


def imported(source: str) -> set[str]:
    names = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            names |= {node.module} | {f"{node.module}.{a.name}" for a in node.names}
    return names


def problems(source: str) -> list[str]:
    found = [n for n in imported(source) if n.split(".")[0] in MODULES]
    found += [n for n in imported(source) if re.match(r"PySide6\.(QtNetwork|QtWebEngine)", n)]
    return found + [f for f in FUNCTIONS if f in source]


def test_checker_notices_forbidden_code():
    assert problems("import socket")
    assert problems("from PySide6 import QtNetwork")
    assert problems("user32.SendInput(1)")
    assert not problems("import json")


def test_no_forbidden_code():
    assert len(SOURCES) >= 2
    assert {p.name: problems(p.read_text(encoding="utf-8")) for p in SOURCES if problems(p.read_text("utf-8"))} == {}


# Everything that is not on these lists is refused, so new ways to reach the game or the internet are noticed too.

USED_MODULES = {
    "PIL", "PySide6", "base64", "collections", "concurrent", "ctypes", "dataclasses", "datetime", "decimal", "difflib",
    "functools", "io", "json", "ledger", "logging", "numpy", "os", "pathlib", "re", "shutil", "sys", "traceback",
    "winrt",
}  # fmt: skip
WINDOWS_CALLS = {  # asks for the front window, its place and the mouse position, and registers the keys
    "GetForegroundWindow", "GetWindowTextW", "GetClientRect", "ClientToScreen", "GetCursorPos",
    "RegisterHotKey", "UnregisterHotKey", "DwmFlush",
}  # fmt: skip


def test_only_known_modules_are_used():
    used = {name.split(".")[0] for p in SOURCES for name in imported(p.read_text("utf-8"))}
    assert used - USED_MODULES == set()


def test_only_known_windows_functions_are_called():
    calls = {c for p in SOURCES for c in re.findall(r"_(?:user32|dwmapi)\.(\w+)", p.read_text("utf-8"))}
    assert calls - {"restype", "argtypes"} - WINDOWS_CALLS == set()
    assert {p.name for p in SOURCES if "ctypes" in imported(p.read_text("utf-8"))} == {"win.py"}


@pytest.mark.parametrize("word,places", [("ImageGrab.grab(", {"win.py": 1}), (".mimeData(", {"__main__.py": 1})])
def test_screen_and_clipboard_are_read_in_one_place_only(word, places):
    found = {p.name: p.read_text("utf-8").count(word) for p in SOURCES}
    assert {name: count for name, count in found.items() if count} == places
    others = ("grabWindow", "clipboard().text", "clipboard().image", "setText(text, mode", "GetClipboardData", "BitBlt")
    assert not [p.name for p in SOURCES for other in others if other in p.read_text("utf-8")]


def test_code_with_known_flaws_in_the_packages_is_not_used():
    """ImageMath (CVE-2026-137940) and loading of font files (CVE-2026-124650, CVE-2026-124632)."""
    flawed = ("ImageMath", "addApplicationFont", "QRawFont", "FontLoader", "ImageFont")
    assert not [(p.name, word) for p in SOURCES for word in flawed if word in p.read_text("utf-8")]
