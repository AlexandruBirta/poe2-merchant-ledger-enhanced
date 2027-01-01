"""The app must never gain code for network, game memory, hooks or simulated input."""

import ast
import re
from pathlib import Path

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
