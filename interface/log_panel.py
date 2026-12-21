"""Log panel for AutoExcel interface.

Displays activity logs, errors, and recovery attempts.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QTextEdit, QVBoxLayout, QWidget


class LogPanel(QWidget):
    """Panel displaying application activity logs."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.log_text = QTextEdit()
        self.log_text.setObjectName("logPanel")
        self.log_text.setReadOnly(True)
        self.log_text.setPlaceholderText("Activity log will appear here...")
        layout.addWidget(self.log_text)

    def add_log(self, message: str, level: str = "INFO") -> None:
        """Add a log entry."""
        from datetime import datetime
        timestamp = datetime.now().strftime("%H:%M:%S")
        formatted = f"[{timestamp}] {level}: {message}"
        self.log_text.append(formatted)
        # Auto-scroll to bottom
        scrollbar = self.log_text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def clear(self) -> None:
        """Clear the log."""
        self.log_text.clear()

    def info(self, message: str) -> None:
        self.add_log(message, "INFO")

    def warning(self, message: str) -> None:
        self.add_log(message, "WARNING")

    def error(self, message: str) -> None:
        self.add_log(message, "ERROR")

    def success(self, message: str) -> None:
        self.add_log(message, "SUCCESS")