"""Runs the whole app once with pictures instead of the game, and prints what it touched. Used by test_safety.py.

It needs a process of its own, because Python cannot remove an audit hook again.
"""

import json
import os
import sys
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ.setdefault("QT_QPA_FONTDIR", "C:/Windows/Fonts")
ROOT, FOLDER = Path(__file__).parent.parent, Path(sys.argv[1])
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
WRITES = os.O_WRONLY | os.O_RDWR | os.O_CREAT
seen = {"network": [], "programs": [], "windows": [], "written": [], "pictures": 0, "clipboard": 0}


def watch(event, args):
    if event.startswith(("socket.", "urllib.", "http.", "ftplib.", "smtplib.", "ssl.")):
        seen["network"].append(event)
    elif event.startswith(("subprocess.", "os.system", "os.startfile", "os.exec", "os.spawn", "_winapi.CreateProcess")):
        seen["programs"].append(event)
    elif event == "ctypes.dlsym":
        seen["windows"].append(str(args[1]))
    elif event == "open" and isinstance(args[0], str) and args[2] & WRITES:
        seen["written"].append(args[0])


sys.addaudithook(watch)

from helpers import full_screen, item  # noqa: E402
from PIL import Image, ImageGrab  # noqa: E402
from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from ledger import __main__, autostart, win  # noqa: E402


class FakeUser32:
    def RegisterHotKey(self, *_):  # noqa: N802
        return 1

    UnregisterHotKey = RegisterHotKey


def picture(*_, **__):
    seen["pictures"] += 1
    return screen


def read_clipboard(app, original=__main__.App._read_clipboard):
    seen["clipboard"] += 1
    return original(app)


mouse = (1700, 1300)
ImageGrab.grab = picture
win._foreground = lambda: (1, win.GAME_TITLE)
win._client_area = lambda _: win.GameWindow(0, 0, 2560, 1440)
win.mouse_in = lambda _: mouse
autostart._run_key = lambda: QSettings(str(FOLDER / "run.ini"), QSettings.Format.IniFormat)
QMessageBox.question = staticmethod(lambda *_: QMessageBox.StandardButton.Yes)
__main__.App._read_clipboard = read_clipboard
with Image.open(ROOT / "docs/reference/full-screen-solo7-new-order.png") as file:
    screen = full_screen(file.convert("RGB"))

qt = QApplication([])
app = __main__.App(FOLDER, FakeUser32())
app.start()
QTest.qWait(600)  # the timers run, and nothing may be read
before_any_key = seen["pictures"] + seen["clipboard"]

for action in ("record_tab", "check", "prices", "overlay", "overlay", "record_all"):
    app.hotkeys.pressed.emit(action)
mouse = (53, 250)
QTest.qWait(200)
QGuiApplication.clipboard().setText(item().raw)  # what the game does after Ctrl+C
QTest.qWait(200)
for page in range(app.window.pages.count()):
    app.window.pages.setCurrentIndex(page)
    QTest.qWait(20)
for action in ("record_all", "check"):
    app.bar.clicked.emit(action)
result = {"recorded": sum(i.item is not None for i in app.store.data.items), "sales": len(app.store.data.sales)}
problem = app.controller.health.problem
app.quit()
print(json.dumps({**seen, **result, "before_any_key": before_any_key, "problem": problem}))
