"""The app must never gain code for network, game memory, hooks or simulated input."""

import ast
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from ledger import NOTICE

ROOT = Path(__file__).parent.parent
SOURCES = sorted((ROOT / "ledger").rglob("*.py"))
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


OS_USED = {"os.environ", "os.replace", "os.fsync"}  # os.system, os.startfile and others would start programs
QT_USED = {"PySide6.QtCore", "PySide6.QtGui", "PySide6.QtWidgets"}


def code_problems(source: str) -> list[str]:
    """Ways around the lists above: code made from text, calls by name, and programs started by Python or Qt."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in {"eval", "exec", "compile", "__import__", "getattr"}:
                found.append(node.func.id)
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "os":
            if f"os.{node.attr}" not in OS_USED:
                found.append(f"os.{node.attr}")
        if isinstance(node, ast.ImportFrom) and node.module == "os":
            found.append("from os import")
        if (
            isinstance(node, ast.ImportFrom)
            and (node.module or "").startswith("PySide6")
            and node.module not in QT_USED
        ):
            found.append(node.module)
        if isinstance(node, ast.Subscript) and ast.unparse(node.value).endswith(("user32", "dwmapi")):
            found.append(ast.unparse(node))
    return found + [word for word in ("QProcess", "importlib", "windll", "http://", "https://") if word in source]


@pytest.mark.parametrize("bad", [
    "os.system('x')", "os.startfile('x')", "from os import system", "eval('1')", "getattr(_user32, 'Send' + 'Input')",
    "_user32['SendInput']", "from PySide6.QtDBus import QDBus", "ctypes.windll.user32", "QProcess()", "a = 'https://x'",
])  # fmt: skip
def test_checker_notices_ways_around_it(bad):
    assert code_problems(bad)


def test_no_ways_around_the_lists():
    assert {p.name: found for p in SOURCES if (found := code_problems(p.read_text("utf-8")))} == {}


def test_only_folders_and_files_of_this_pc_are_opened():
    text = "".join(p.read_text("utf-8") for p in SOURCES)
    assert text.count("openUrl(") == text.count("openUrl(QUrl.fromLocalFile(") == 1


def test_only_known_packages_are_installed():
    """A new package is new code on the user's PC, so the owner decides about it."""
    wanted = (ROOT / "requirements.in").read_text("utf-8").split()
    names = {line.lower().replace(".", "-") for line in wanted}
    assert names == {
        "numpy", "pillow", "pyside6-essentials", "winrt-runtime", "winrt-windows-foundation",
        "winrt-windows-foundation-collections", "winrt-windows-globalization", "winrt-windows-graphics-imaging",
        "winrt-windows-media-ocr", "winrt-windows-storage-streams",
    }  # fmt: skip
    locked = re.findall(
        r"^[\w-]+==[^\n]*\n(?:    --hash=sha256:\w{64}.*\n)+", (ROOT / "requirements.txt").read_text("utf-8"), re.M
    )
    assert (
        len(locked) == len(re.findall(r"^[\w-]+==", (ROOT / "requirements.txt").read_text("utf-8"), re.M)) >= len(names)
    )


def test_notice_is_worded_as_ggg_asks():
    """https://www.pathofexile.com/developer/docs, Third-Party Notice."""
    assert NOTICE == "This product isn't affiliated with or endorsed by Grinding Gear Games in any way."
    assert NOTICE in (ROOT / "README.md").read_text("utf-8")


# The lists above read the code. This runs it.


@pytest.fixture(scope="module")
def whole_run(tmp_path_factory):
    folder = tmp_path_factory.mktemp("whole")
    command = [sys.executable, "-B", str(Path(__file__).parent / "whole_run.py"), str(folder)]
    done = subprocess.run(command, capture_output=True, text=True, timeout=50)
    assert done.returncode == 0, done.stderr
    return folder, json.loads(done.stdout.splitlines()[-1])


def test_whole_run_did_real_work(whole_run):
    _, seen = whole_run
    assert seen["recorded"] == 1 and seen["sales"] > 5 and seen["problem"] is None


def test_whole_run_reads_once_for_each_key(whole_run):
    """Timers ran, pages were opened and the bar was clicked. Only 3 keys that read and 1 copy count."""
    _, seen = whole_run
    assert (seen["before_any_key"], seen["pictures"], seen["clipboard"]) == (0, 3, 1)


def test_whole_run_stays_on_this_pc(whole_run):
    folder, seen = whole_run
    assert seen["network"] == [] and seen["programs"] == []
    assert set(seen["windows"]) - {"GetLastError"} <= WINDOWS_CALLS
    assert seen["written"] and all(Path(place).parent == folder for place in seen["written"])
    assert {p.name for p in folder.iterdir()} <= {"data.json", "data.json.bak", "settings.json", "ledger.log"}


def test_whole_run_leaves_nothing_private_in_the_log(whole_run):
    folder, _ = whole_run
    log, data = (folder / "ledger.log").read_text("utf-8"), json.loads((folder / "data.json").read_text("utf-8"))
    names = {sale["name"] for sale in data["sales"]} | {"Glyph Scar", "chaos", "divine", "exalted"}
    assert log.count("key ") == 3 and not [name for name in names if name in log]


def test_code_with_known_flaws_in_the_packages_is_not_used():
    """ImageMath (CVE-2026-137940) and loading of font files (CVE-2026-124650, CVE-2026-124632)."""
    flawed = ("ImageMath", "addApplicationFont", "QRawFont", "FontLoader", "ImageFont")
    assert not [(p.name, word) for p in SOURCES for word in flawed if word in p.read_text("utf-8")]
