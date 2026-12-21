"""Main window for AutoExcel interface.

The primary desktop application window.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QSplitter, QTabWidget, QStatusBar, QLabel,
)

from interface.task_panel import TaskPanel
from interface.settings_panel import SettingsPanel
from interface.log_panel import LogPanel
from interface.widgets import ConnectionWidget
from interface.styles import apply_styles


class MainWindow(QMainWindow):
    """Main application window for AutoExcel."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("AutoExcel - Autonomous Excel Operator")
        self.resize(1200, 800)

        self._setup_ui()
        self._setup_signals()

        # Status update timer
        self._status_timer = QTimer()
        self._status_timer.timeout.connect(self._update_status)
        self._status_timer.start(2000)

    def _setup_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        # Connection status bar
        self.connection_widget = ConnectionWidget()
        layout.addWidget(self.connection_widget)

        # Main splitter
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left panel: Task panel
        self.task_panel = TaskPanel()
        splitter.addWidget(self.task_panel)

        # Right panel: Tabs for settings and log
        self.tab_widget = QTabWidget()
        self.settings_panel = SettingsPanel()
        self.log_panel = LogPanel()

        self.tab_widget.addTab(self.settings_panel, "Settings")
        self.tab_widget.addTab(self.log_panel, "Activity Log")

        splitter.addWidget(self.tab_widget)
        splitter.setSizes([400, 800])

        layout.addWidget(splitter)

        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("AutoExcel ready")

    def _setup_signals(self) -> None:
        self.task_panel.start_requested.connect(self._on_task_start)
        self.task_panel.pause_requested.connect(self._on_task_pause)
        self.task_panel.stop_requested.connect(self._on_task_stop)
        self.settings_panel.settings_changed.connect(self._on_settings_changed)

    def _on_task_start(self, instruction: str) -> None:
        self.log_panel.info(f"Task started: {instruction}")
        self.task_panel.set_running(True)
        self.status_bar.showMessage("Task running...")
        # This will be connected to the automation engine
        self._emit_task_started(instruction)

    def _on_task_pause(self) -> None:
        self.log_panel.warning("Task paused by user")
        self.task_panel.set_paused(True)
        self.status_bar.showMessage("Task paused")

    def _on_task_stop(self) -> None:
        self.log_panel.error("Emergency stop triggered")
        self.task_panel.set_running(False)
        self.task_panel.set_paused(False)
        self.status_bar.showMessage("Task stopped")

    def _on_settings_changed(self, settings: dict) -> None:
        self.log_panel.info(f"Settings changed: {settings.get('provider', 'unknown')}")
        self._emit_settings_changed(settings)

    def _update_status(self) -> None:
        # Periodic status update - would connect to actual engine
        pass

    def _emit_task_started(self, instruction: str) -> None:
        """Hook for connecting to automation engine."""
        pass

    def _emit_settings_changed(self, settings: dict) -> None:
        """Hook for connecting to automation engine."""
        pass

    def log_message(self, message: str, level: str = "INFO") -> None:
        """Add a message to the activity log."""
        if level == "ERROR":
            self.log_panel.error(message)
        elif level == "WARNING":
            self.log_panel.warning(message)
        elif level == "SUCCESS":
            self.log_panel.success(message)
        else:
            self.log_panel.info(message)

    def set_task_running(self, running: bool) -> None:
        self.task_panel.set_running(running)

    def set_task_paused(self, paused: bool) -> None:
        self.task_panel.set_paused(paused)

    def set_progress(self, value: int) -> None:
        self.task_panel.set_progress(value)