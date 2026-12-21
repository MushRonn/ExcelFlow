"""Widgets for AutoExcel interface.

Reusable UI widgets.
"""

from __future__ import annotations

from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QHBoxLayout
from PySide6.QtCore import Qt


class StatusWidget(QWidget):
    """A simple status indicator widget."""

    def __init__(self, label: str, parent=None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.label = QLabel(label)
        self.value = QLabel("Unknown")
        self.value.setStyleSheet("color: #8a8a8a; font-weight: bold;")

        layout.addWidget(self.label)
        layout.addStretch()
        layout.addWidget(self.value)

    def set_value(self, text: str, color: str = "#d4d4d4") -> None:
        self.value.setText(text)
        self.value.setStyleSheet(f"color: {color}; font-weight: bold;")


class ConnectionWidget(QWidget):
    """Connection status widget."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)

        self.chrome_status = StatusWidget("Chrome:", self)
        self.excel_status = StatusWidget("Excel Online:", self)
        self.ai_status = StatusWidget("AI Provider:", self)

        layout.addWidget(self.chrome_status)
        layout.addWidget(self.excel_status)
        layout.addWidget(self.ai_status)

    def set_chrome_connected(self, connected: bool) -> None:
        color = "#4caf50" if connected else "#f44336"
        self.chrome_status.set_value("Connected" if connected else "Disconnected", color)

    def set_excel_connected(self, connected: bool) -> None:
        color = "#4caf50" if connected else "#f44336"
        self.excel_status.set_value("Connected" if connected else "Disconnected", color)

    def set_ai_connected(self, connected: bool) -> None:
        color = "#4caf50" if connected else "#f44336"
        self.ai_status.set_value("Connected" if connected else "Disconnected", color)