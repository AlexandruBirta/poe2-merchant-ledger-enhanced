"""One dark look for the bar and all windows."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication

PANEL, SURFACE, RAISED, TEXT, MUTED = "#16181D", "#23262E", "#323743", "#E8EAED", "#A5ABB6"
RED_TEXT = "#FF8787"
RED, GREEN, YELLOW = "#E03131", "#40C057", "#F2C037"

STYLE = f"""
QWidget {{ color: {TEXT}; }}
QMainWindow, QDialog, QMessageBox, QWidget#page, QWidget#prices {{ background: {PANEL}; }}
QWidget#sidebar {{ background: #101216; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; }}
QFrame[kind="card"], QFrame[kind="main card"] {{ background: #1D2026; border: 1px solid #2A2E37; border-radius: 12px; }}
QFrame[kind="main card"] {{ border: 1px solid {YELLOW}; }}
QLabel[kind="title"] {{ font-size: 22px; font-weight: 600; }}
QLabel[kind="heading"] {{ font-size: 15px; font-weight: 600; }}
QLabel[kind="value"] {{ font-size: 18px; font-weight: 600; }}
QLabel[kind="hint"] {{ color: {MUTED}; }}
QToolTip {{ background: {SURFACE}; color: {TEXT}; border: 1px solid {RAISED}; padding: 4px; }}
QPushButton, QComboBox, QLineEdit, QKeySequenceEdit {{
    background: {SURFACE}; border: 1px solid {RAISED}; border-radius: 6px; padding: 6px 12px; }}
QPushButton:hover, QComboBox:hover {{ background: {RAISED}; }}
QPushButton:focus, QComboBox:focus, QLineEdit:focus, QTableWidget:focus {{ border-color: {YELLOW}; }}
QPushButton[kind="nav"] {{
    background: transparent; border: 1px solid transparent; border-radius: 8px; padding: 9px 12px; text-align: left; }}
QPushButton[kind="nav"]:hover {{ background: {SURFACE}; }}
QPushButton[kind="nav"]:checked {{ background: {RAISED}; }}
QPushButton[kind="nav"]:focus {{ border-color: {YELLOW}; }}
QPushButton[alert="true"] {{ color: {RED_TEXT}; }}
QPushButton:disabled {{ color: {MUTED}; }}
QComboBox QAbstractItemView {{ background: {SURFACE}; selection-background-color: {RAISED}; }}
QTableWidget, QPlainTextEdit {{
    background: {SURFACE}; alternate-background-color: #1D2026; border: 1px solid {RAISED}; border-radius: 6px;
    gridline-color: transparent; selection-background-color: {RAISED}; selection-color: {TEXT}; }}
QTableWidget::item {{ padding: 0 8px; }}
QHeaderView::section {{ background: {PANEL}; color: {MUTED}; border: none; padding: 6px 8px; }}
QTableCornerButton::section {{ background: {PANEL}; border: none; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {MUTED}; border-radius: 4px; }}
QCheckBox::indicator:checked {{ background: {GREEN}; border-color: {GREEN}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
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
