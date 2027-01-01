"""One dark look for the bar and all windows."""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication

PANEL, CARD, SURFACE, RAISED, TEXT, MUTED = "#16181D", "#1D2026", "#262A33", "#353B48", "#E8EAED", "#A5ABB6"
LINE = "#2A2E37"
RED_TEXT = "#FF8787"
RED, GREEN, YELLOW = "#E03131", "#40C057", "#F2C037"

ASSETS = (Path(__file__).parent / "assets").as_posix()

STYLE = f"""
QWidget {{ color: {TEXT}; }}
QMainWindow, QDialog, QMessageBox, QWidget#page, QWidget#prices {{ background: {PANEL}; }}
QWidget#sidebar {{ background: #101216; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; }}
QFrame[kind="card"], QFrame[kind="main card"] {{
    background: {CARD}; border: 1px solid {LINE}; border-radius: 12px; }}
QFrame[kind="main card"] {{ border: 1px solid {YELLOW}; }}
QLabel[kind="title"] {{ font-size: 22px; font-weight: 600; }}
QLabel[kind="heading"] {{ font-size: 15px; font-weight: 600; }}
QLabel[kind="value"] {{ font-size: 18px; font-weight: 600; }}
QLabel[kind="hint"] {{ color: {MUTED}; }}
QLabel[kind="pill"] {{ border-radius: 4px; padding: 2px 8px; font-weight: 600; }}
QToolTip {{ background: {SURFACE}; color: {TEXT}; border: 1px solid {RAISED}; padding: 4px; }}
QPushButton, QComboBox, QLineEdit, QSpinBox {{
    background: {SURFACE}; border: 1px solid {RAISED}; border-radius: 6px; padding: 0 12px; min-height: 30px; }}
QKeySequenceEdit {{ background: transparent; border: none; }}
QPushButton:hover, QComboBox:hover, QSpinBox:hover, QLineEdit:hover {{ background: {RAISED}; }}
QPushButton:focus, QComboBox:focus, QLineEdit:focus, QSpinBox:focus, QTableWidget:focus {{ border-color: {YELLOW}; }}
QComboBox {{ padding-right: 26px; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox::down-arrow {{ image: url("{ASSETS}/down.png"); width: 12px; height: 12px; }}
QSpinBox::up-button, QSpinBox::down-button {{ background: transparent; border: none; width: 26px; }}
QSpinBox::up-button {{ subcontrol-position: top right; margin-top: 2px; }}
QSpinBox::down-button {{ subcontrol-position: bottom right; margin-bottom: 2px; }}
QSpinBox::up-arrow {{ image: url("{ASSETS}/up.png"); width: 12px; height: 12px; }}
QSpinBox::down-arrow {{ image: url("{ASSETS}/down.png"); width: 12px; height: 12px; }}
QGroupBox {{ border: none; margin-top: 26px; font-weight: 600; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 0; }}
QPushButton[kind="nav"] {{
    background: transparent; border: 1px solid transparent; border-radius: 8px; min-height: 36px; text-align: left; }}
QPushButton[kind="nav"]:hover {{ background: {SURFACE}; }}
QPushButton[kind="nav"]:checked {{ background: {RAISED}; }}
QPushButton[kind="nav"]:focus {{ border-color: {YELLOW}; }}
QPushButton[alert="true"] {{ color: {RED_TEXT}; }}
QPushButton:disabled {{ color: {MUTED}; background: transparent; }}
QComboBox QAbstractItemView {{ background: {SURFACE}; selection-background-color: {RAISED}; }}
QTableWidget {{
    background: {CARD}; alternate-background-color: #21252C; border: 1px solid {LINE}; border-radius: 12px;
    padding: 6px; selection-background-color: {RAISED}; selection-color: {TEXT}; }}
QTableWidget::item {{ padding: 0 8px; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: {CARD}; color: {MUTED}; border: none; padding: 6px 11px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {MUTED}; border-radius: 4px; }}
QCheckBox::indicator:checked {{ background: {GREEN}; border-color: {GREEN}; image: url("{ASSETS}/tick.png"); }}
QScrollBar:vertical {{ background: transparent; width: 16px; margin-left: 6px; }}
QScrollBar::handle:vertical {{ background: {RAISED}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{
    background: none; height: 0; }}
QMenu {{ background: {SURFACE}; border: 1px solid {RAISED}; }}
QMenu::item {{ padding: 6px 24px; }}
QMenu::item:selected {{ background: {RAISED}; }}
"""


def apply_dark(app: QApplication) -> None:
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark)  # dark title bars
    app.setStyle("Fusion")
    font = QFont("Segoe UI")
    font.setPixelSize(13)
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
