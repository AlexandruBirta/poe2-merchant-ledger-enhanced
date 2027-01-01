"""Start of the app:   python -m ledger"""

import logging
import os
import sys
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QLockFile, Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QMessageBox

from ledger import APP_NAME, screens, win
from ledger.app import GAME_MS, Controller
from ledger.bar import Bar
from ledger.flow import Flow
from ledger.intake import Intake
from ledger.main_window import MainWindow, open_path
from ledger.overlay import Overlay
from ledger.recording import Recorder
from ledger.settings import load
from ledger.store import Store, StoreError
from ledger.theme import apply_dark
from ledger.tray import Tray, app_icon
from ledger.window import PricesWindow

log = logging.getLogger("ledger")


class App:
    """All parts of the running app."""

    def __init__(self, folder: Path, user32=win._user32, lock: QLockFile | None = None):
        self.folder, self.stopped = folder, False
        self._lock = lock  # kept as long as the app runs
        self._log = set_up_log(folder)
        self.store = Store(folder / "data.json")
        self.settings = load(folder / "settings.json")
        self.hotkeys = win.Hotkeys(user32)
        self.overlay, self.bar, self.prices = Overlay(self.settings), Bar(self.settings), PricesWindow(self.store)
        flow = Flow(Recorder(self.store), self.store, lambda action: self.settings.keys[action])
        self.controller = Controller(
            self.store,
            flow,
            Intake(self.store),
            self.settings,
            self.overlay,
            self.bar,
            self.prices,
            capture=win.capture,
            mouse=win.mouse_in,
            find_game=win.find_game,
            screens=lambda: (screens.screens(), screens.primary()),
            clock=lambda: datetime.now().astimezone(),
        )
        self.window = MainWindow(self.controller, self.hotkeys.bind, folder)
        self.window.setWindowIcon(app_icon())
        self.tray = Tray(
            {
                "Open": self.open_window,
                "Recorded prices": lambda: self.controller.key("prices"),
                "Open data folder": lambda: open_path(folder),
                "Quit": self.quit,
            }
        )
        self._connect()

    def _connect(self) -> None:
        self.controller.front_changed.connect(self.hotkeys.set_active)
        self.controller.settings_changed.connect(self.save_settings)
        self.hotkeys.pressed.connect(self.controller.key)
        self.hotkeys.problem.connect(self.controller.set_key_problem)
        for action, keys in self.settings.keys.items():
            self.hotkeys.bind(action, keys)
        self.bar.clicked.connect(self.controller.click)
        self.bar.changed.connect(self.save_settings)
        self.bar.settings_wanted.connect(self.open_window)
        self._clipboard = QGuiApplication.clipboard()
        self._clipboard.dataChanged.connect(self._clipboard_changed)
        self._game_timer = QTimer(interval=GAME_MS)
        self._game_timer.timeout.connect(self.controller.game_tick)
        (self.folder / "show").unlink(missing_ok=True)
        self._watcher = QFileSystemWatcher([str(self.folder)])
        self._watcher.directoryChanged.connect(self.look_for_second_start)

    def start(self, tray: bool = False) -> None:
        """With `tray`, started together with Windows, no window opens."""
        self.tray.show()
        self._game_timer.start()
        if not tray:
            self.open_window()
        if self.store.damaged:
            QMessageBox.warning(
                self.window,
                APP_NAME,
                "The data file could not be read, so an older copy is used. The last changes may be missing: press "
                f"{self.settings.keys['check']} in your merchant tabs and in Sales History.\n\n"
                f"The unreadable file was kept:\n{self.store.damaged}",
            )
        log.info("started")

    def open_window(self) -> None:
        self.window.show()
        self.window.setWindowState(self.window.windowState() & ~Qt.WindowState.WindowMinimized)
        self.window.raise_()
        self.window.activateWindow()

    def look_for_second_start(self) -> None:
        signal = self.folder / "show"
        if signal.exists():
            signal.unlink(missing_ok=True)
            self.open_window()

    def save_settings(self) -> None:
        self.settings.save(self.folder / "settings.json")

    def quit(self) -> None:
        self.stop()
        QApplication.quit()

    def stop(self) -> None:
        if self.stopped:
            return
        self.stopped = True
        self._game_timer.stop()
        self.controller.mouse_timer.stop()
        self._clipboard.dataChanged.disconnect(self._clipboard_changed)
        self.hotkeys.set_active(False)
        for window in (self.overlay, self.bar, self.prices, self.window, self.tray):
            window.hide()
        for save in (self.store.save, self.save_settings):
            try:
                save()  # everything important was saved before, so a full disk must not keep the app alive
            except Exception as error:
                self.controller.failed(error)
        log.info("stopped")
        log.removeHandler(self._log)
        self._log.close()
        if self._lock:
            self._lock.unlock()

    def _clipboard_changed(self) -> None:
        self.controller.clipboard_changed(self._read_clipboard)

    def _read_clipboard(self) -> str:
        content = self._clipboard.mimeData()
        if content is None or not content.formats():
            raise OSError("the clipboard is locked or empty")
        return content.text()


def set_up_log(folder: Path) -> RotatingFileHandler:
    """Results and errors only, never item names, prices or copied text. At most 3 files of 1 MB."""
    for old in log.handlers[:]:
        log.removeHandler(old)
        old.close()
    handler = RotatingFileHandler(folder / "ledger.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    return handler


def main(folder: Path | None = None) -> int:
    folder = folder or Path(os.environ["LOCALAPPDATA"]) / "PoE2MerchantLedgerEnhanced"
    folder.mkdir(parents=True, exist_ok=True)
    qt = QApplication.instance() or QApplication(sys.argv[:1])
    lock = QLockFile(str(folder / "lock"))
    lock.setStaleLockTime(0)  # it stays for hours, so its age says nothing
    if not lock.tryLock(0):
        (folder / "show").touch()  # the running app sees this file and opens its window
        return 0
    qt.setApplicationName(APP_NAME)
    qt.setQuitOnLastWindowClosed(False)
    apply_dark(qt)
    try:
        app = App(folder, lock=lock)
    except StoreError as error:
        QMessageBox.critical(None, APP_NAME, f"{error}\n\nNothing was changed. Rename both files to start empty.")
        return 1
    except Exception as error:
        QMessageBox.critical(
            None, APP_NAME, f"The app could not start ({type(error).__name__}).\n\nData folder: {folder}"
        )
        return 1
    sys.excepthook = lambda _kind, error, _trace: app.controller.failed(error)
    app.start(tray="tray" in sys.argv[1:])
    return qt.exec()


if __name__ == "__main__":
    sys.exit(main())
