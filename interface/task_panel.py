"""Task panel for AutoExcel interface.

Natural-language instruction input and task controls.
"""

from __future__ import annotations

from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QTextEdit, QLabel, QProgressBar,
)


class TaskPanel(QWidget):
    """Panel for task input and execution controls."""

    # Signals
    start_requested = Signal(str)  # instruction
    pause_requested = Signal()
    resume_requested = Signal()
    stop_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)

        # Instruction label
        label = QLabel("Enter your task instruction:")
        label.setStyleSheet("font-weight: bold;")
        layout.addWidget(label)

        # Instruction input
        self.instruction_input = QTextEdit()
        self.instruction_input.setPlaceholderText(
            "Example: Create an employee attendance workbook with "
            "employee information, attendance records, and a dashboard."
        )
        self.instruction_input.setMaximumHeight(100)
        layout.addWidget(self.instruction_input)

        # Button row
        button_layout = QHBoxLayout()

        self.start_button = QPushButton("Start Task")
        self.start_button.setMinimumHeight(35)
        self.start_button.clicked.connect(self._on_start)
        button_layout.addWidget(self.start_button)

        self.pause_button = QPushButton("Pause")
        self.pause_button.setObjectName("pauseResume")
        self.pause_button.setMinimumHeight(35)
        self.pause_button.setEnabled(False)
        self.pause_button.clicked.connect(self._on_pause)
        button_layout.addWidget(self.pause_button)

        self.stop_button = QPushButton("Emergency Stop")
        self.stop_button.setObjectName("emergencyStop")
        self.stop_button.setMinimumHeight(35)
        self.stop_button.clicked.connect(self._on_stop)
        button_layout.addWidget(self.stop_button)

        layout.addLayout(button_layout)

        # Progress bar
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        layout.addWidget(self.progress)

        # Status label
        self.status_label = QLabel("Idle")
        self.status_label.setStyleSheet("color: #8a8a8a; font-style: italic;")
        layout.addWidget(self.status_label)

    def _on_start(self) -> None:
        instruction = self.instruction_input.toPlainText().strip()
        if instruction:
            self.start_requested.emit(instruction)

    def _on_pause(self) -> None:
        self.pause_requested.emit()

    def _on_stop(self) -> None:
        self.stop_requested.emit()

    def set_instruction(self, text: str) -> None:
        self.instruction_input.setPlainText(text)

    def get_instruction(self) -> str:
        return self.instruction_input.toPlainText().strip()

    def set_running(self, running: bool) -> None:
        self.start_button.setEnabled(not running)
        self.pause_button.setEnabled(running)
        self.stop_button.setEnabled(running)
        if running:
            self.status_label.setText("Running...")
            self.status_label.setStyleSheet("color: #4fc3f7; font-weight: bold;")
        else:
            self.status_label.setText("Idle")
            self.status_label.setStyleSheet("color: #8a8a8a; font-style: italic;")

    def set_paused(self, paused: bool) -> None:
        if paused:
            self.pause_button.setText("Resume")
            self.status_label.setText("Paused")
            self.status_label.setStyleSheet("color: #e8a33d; font-weight: bold;")
        else:
            self.pause_button.setText("Pause")
            self.status_label.setText("Running...")
            self.status_label.setStyleSheet("color: #4fc3f7; font-weight: bold;")

    def set_progress(self, value: int) -> None:
        self.progress.setValue(value)

    def clear(self) -> None:
        self.instruction_input.clear()
        self.progress.setValue(0)