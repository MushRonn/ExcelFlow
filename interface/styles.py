"""UI styles for AutoExcel."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QApplication


DARK_STYLESHEET = """
QMainWindow {
    background-color: #1e1e1e;
    color: #d4d4d4;
}
QWidget {
    background-color: #1e1e1e;
    color: #d4d4d4;
    font-family: 'Segoe UI', sans-serif;
    font-size: 10pt;
}
QPushButton {
    background-color: #0e639c;
    color: white;
    border: none;
    padding: 6px 12px;
    border-radius: 4px;
    font-weight: bold;
}
QPushButton:hover {
    background-color: #1177d4;
}
QPushButton:pressed {
    background-color: #0c5a8c;
}
QPushButton:disabled {
    background-color: #4a4a4a;
    color: #8a8a8a;
}
QPushButton#emergencyStop {
    background-color: #c42b1c;
}
QPushButton#emergencyStop:hover {
    background-color: #e84533;
}
QPushButton#pauseResume {
    background-color: #e8a33d;
}
QPushButton#pauseResume:hover {
    background-color: #f2b85a;
}
QLineEdit, QTextEdit, QComboBox, QSpinBox {
    background-color: #2d2d2d;
    color: #d4d4d4;
    border: 1px solid #3e3e3e;
    padding: 4px;
    border-radius: 3px;
}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus {
    border: 1px solid #0e639c;
}
QLabel {
    color: #d4d4d4;
    background-color: transparent;
}
QGroupBox {
    color: #d4d4d4;
    border: 1px solid #3e3e3e;
    border-radius: 5px;
    margin-top: 10px;
    padding-top: 10px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 5px;
}
QTextEdit#logPanel {
    background-color: #1e1e1e;
    color: #d4d4d4;
    border: 1px solid #3e3e3e;
    font-family: 'Consolas', 'Monaco', monospace;
    font-size: 9pt;
}
QProgressBar {
    border: 1px solid #3e3e3e;
    border-radius: 3px;
    text-align: center;
    background-color: #2d2d2d;
}
QProgressBar::chunk {
    background-color: #0e639c;
}
QTabWidget::pane {
    border: 1px solid #3e3e3e;
    background-color: #1e1e1e;
}
QTabBar::tab {
    background-color: #2d2d2d;
    color: #d4d4d4;
    padding: 8px 16px;
    border-top: 1px solid #3e3e3e;
    border-left: 1px solid #3e3e3e;
    border-right: 1px solid #3e3e3e;
}
QTabBar::tab:selected {
    background-color: #0e639c;
    color: white;
}
QTabBar::tab:hover {
    background-color: #3e3e3e;
}
QStatusBar {
    background-color: #1e1e1e;
    color: #d4d4d4;
    border-top: 1px solid #3e3e3e;
}
"""


def apply_styles(app: QApplication) -> None:
    """Apply the dark theme stylesheet to the application."""
    app.setStyleSheet(DARK_STYLESHEET)