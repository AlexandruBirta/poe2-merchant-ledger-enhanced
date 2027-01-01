"""One dark look for the bar and all windows."""

import re
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication

PANEL, CARD, SURFACE, RAISED, TEXT, MUTED = "#16181D", "#1D2026", "#262A33", "#353B48", "#E8EAED", "#BAC0CB"
LINE = "#2A2E37"
TEXT_SIZE, ROW = 17, 38  # pixels, readable at 2560x1440 without Windows scaling
RED_TEXT = "#FF8787"
RED, GREEN, YELLOW = "#E03131", "#40C057", "#F2C037"

ASSETS = (Path(__file__).parent / "assets").as_posix()

STYLE = f"""
QWidget {{ color: {TEXT}; font-size: {TEXT_SIZE}px; }}
QMainWindow, QDialog, QMessageBox, QWidget#page, QWidget#prices {{ background: {PANEL}; }}
QWidget#sidebar {{ background: #101216; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; }}
QFrame[kind="card"], QFrame[kind="main card"] {{
    background: {CARD}; border: 1px solid {LINE}; border-radius: 12px; }}
QFrame[kind="main card"] {{ border: 1px solid {YELLOW}; }}
QLabel[kind="title"] {{ font-size: 28px; font-weight: 600; }}
QLabel[kind="heading"] {{ font-size: 20px; font-weight: 600; }}
QLabel[kind="value"] {{ font-size: 24px; font-weight: 600; }}
QLabel[kind="hint"] {{ color: {MUTED}; }}
QLabel[kind="pill"] {{ border-radius: 5px; padding: 3px 10px; font-weight: 600; }}
QToolTip {{ background: {SURFACE}; color: {TEXT}; border: 1px solid {RAISED}; padding: 6px; }}
QPushButton, QComboBox, QLineEdit, QSpinBox {{
    background: {SURFACE}; border: 1px solid {RAISED}; border-radius: 7px; padding: 0 14px; min-height: 38px; }}
QKeySequenceEdit {{ background: transparent; border: none; }}
QPushButton:hover, QComboBox:hover, QSpinBox:hover, QLineEdit:hover {{ background: {RAISED}; }}
QPushButton:focus, QComboBox:focus, QLineEdit:focus, QSpinBox:focus, QTableWidget:focus {{ border-color: {YELLOW}; }}
QSpinBox {{ min-height: 35px; }}
QComboBox {{ padding-right: 32px; }}
QComboBox::drop-down {{ border: none; width: 32px; }}
QComboBox::down-arrow {{ image: url("{ASSETS}/down.png"); width: 14px; height: 14px; }}
QSpinBox::up-button, QSpinBox::down-button {{ background: transparent; border: none; width: 32px; }}
QSpinBox::up-button {{ subcontrol-position: top right; margin-top: 2px; }}
QSpinBox::down-button {{ subcontrol-position: bottom right; margin-bottom: 2px; }}
QSpinBox::up-arrow {{ image: url("{ASSETS}/up.png"); width: 14px; height: 14px; }}
QSpinBox::down-arrow {{ image: url("{ASSETS}/down.png"); width: 14px; height: 14px; }}
QGroupBox {{ border: none; margin-top: 34px; font-weight: 600; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 0; }}
QPushButton[kind="nav"] {{
    background: transparent; border: 1px solid transparent; border-radius: 8px; min-height: 46px; text-align: left; }}
QPushButton[kind="nav"]:hover {{ background: {SURFACE}; }}
QPushButton[kind="nav"]:checked {{ background: {RAISED}; font-weight: 600; }}
QPushButton[kind="nav"]:focus {{ border-color: {YELLOW}; }}
QPushButton[alert="true"] {{ color: {RED_TEXT}; }}
QPushButton:disabled {{ color: {MUTED}; background: transparent; }}
QComboBox QAbstractItemView {{ background: {SURFACE}; selection-background-color: {RAISED}; }}
QTableWidget {{
    background: {CARD}; alternate-background-color: #21252C; border: 1px solid {LINE}; border-radius: 12px;
    padding: 6px; selection-background-color: {RAISED}; selection-color: {TEXT}; }}
QTableWidget::item {{ padding: 0 8px; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: {CARD}; color: {MUTED}; border: none; padding: 8px 11px; }}
QCheckBox {{ spacing: 10px; }}
QCheckBox::indicator {{ width: 20px; height: 20px; border: 1px solid {MUTED}; border-radius: 4px; }}
QCheckBox::indicator:checked {{ background: {GREEN}; border-color: {GREEN}; image: url("{ASSETS}/tick.png"); }}
QScrollBar:vertical {{ background: transparent; width: 16px; margin-left: 6px; }}
QScrollBar::handle:vertical {{ background: {RAISED}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{
    background: none; height: 0; }}
QMenu {{ background: {SURFACE}; border: 1px solid {RAISED}; }}
QMenu::item {{ padding: 8px 28px; }}
QMenu::item:selected {{ background: {RAISED}; }}
"""


def style(size: int) -> str:
    """The style sheet with all text and controls at this size in percent. Thin lines stay thin."""
    return re.sub(r"\b(\d+)px", lambda m: f"{scaled(int(m[1]), size)}px" if int(m[1]) > 2 else m[0], STYLE)


def scaled(pixels: int, size: int) -> int:
    return round(pixels * size / 100)


def apply_dark(app: QApplication) -> None:
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark)  # dark title bars
    app.setStyle("Fusion")
    font = QFont("Segoe UI")
    font.setPixelSize(TEXT_SIZE)
    app.setFont(font)
    palette = QPalette()
    for role, colour in (
        (QPalette.ColorRole.Window, PANEL),
        (QPalette.ColorRole.Base, SURFACE),
        (QPalette.ColorRole.Button, SURFACE),
        (QPalette.ColorRole.WindowText, TEXT),
        (QPalette.ColorRole.Text, TEXT),
        (QPalette.ColorRole.ButtonText, TEXT),
        (QPalette.ColorRole.PlaceholderText, MUTED),
    ):
        palette.setColor(role, QColor(colour))
    app.setPalette(palette)
    app.setStyleSheet(STYLE)
