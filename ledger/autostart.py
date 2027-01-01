"""Starting together with Windows: one entry in the user's own list of programs, only if the user wants it."""

from pathlib import Path

from PySide6.QtCore import QSettings

NAME = "PoE2MerchantLedgerEnhanced"
START = Path(__file__).parent.parent / "start.bat"


def _run_key() -> QSettings:
    place = r"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run"
    return QSettings(place, QSettings.Format.NativeFormat)


def is_on() -> bool:
    return _run_key().contains(NAME)


def set_on(on: bool) -> None:
    key = _run_key()
    if on:
        key.setValue(NAME, f'"{START}" tray')
    else:
        key.remove(NAME)
    key.sync()
