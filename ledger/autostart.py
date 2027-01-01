"""Starting together with Windows: one entry in the user's own list of programs, only if the user wants it."""

from pathlib import Path

from PySide6.QtCore import QSettings

NAME = "PoE2MerchantLedgerEnhanced"
START = Path(__file__).parent.parent / "start.bat"


def _run_key() -> QSettings:
    place = r"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run"
    return QSettings(place, QSettings.Format.NativeFormat)


def _command() -> str:
    return f'"{START}" tray'


def is_on() -> bool:
    """An entry for another copy of the app, or from before this folder was moved, does not count."""
    return _run_key().value(NAME) == _command()


def set_on(on: bool) -> None:
    key = _run_key()
    if on:
        key.setValue(NAME, _command())
    else:
        key.remove(NAME)
    key.sync()
