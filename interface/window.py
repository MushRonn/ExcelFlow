"""Main window for AutoExcel interface.

The primary desktop application window.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout,
    QSplitter, QTabWidget, QStatusBar,
)

from interface.task_panel import TaskPanel
from interface.settings_panel import SettingsPanel
from interface.log_panel import LogPanel
from interface.widgets import ConnectionWidget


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
        self.task_panel.resume_requested.connect(self._on_task_resume)
        self.task_panel.stop_requested.connect(self._on_task_stop)
        self.settings_panel.settings_changed.connect(self._on_settings_changed)

    def _on_task_start(self, instruction: str) -> None:
        """Handle task start request from the UI.

        Only updates the UI to STARTING state. The agent will confirm
        RUNNING state via its event bus, which is connected in main.py.
        """
        instruction = instruction.strip()
        if not instruction:
            self.log_panel.warning("Cannot start task with empty instruction")
            return
        self.log_panel.info(f"Starting task: {instruction}")
        self.task_panel.set_starting()
        self.status_bar.showMessage("Starting task...")

    def _on_task_pause(self) -> None:
        """Handle task pause request from the UI."""
        self.log_panel.info("Pause requested")
        self.task_panel.set_pausing()
        self.status_bar.showMessage("Pausing...")

    def _on_task_resume(self) -> None:
        """Handle task resume request from the UI."""
        self.log_panel.info("Resume requested")
        self.task_panel.set_resuming()
        self.status_bar.showMessage("Resuming...")

    def _on_task_stop(self) -> None:
        """Handle emergency stop request from the UI."""
        self.log_panel.warning("Emergency stop requested")
        self.task_panel.set_stopping()
        self.status_bar.showMessage("Stopping...")

    def _on_settings_changed(self, settings: dict) -> None:
        self.log_panel.info(f"Settings changed: {settings.get('provider', 'unknown')}")
        self._emit_settings_changed(settings)

    def _update_status(self) -> None:
        # Periodic status update - syncs with agent state
        pass

    def _emit_task_started(self, instruction: str) -> None:
        """Hook for connecting to automation engine."""
        pass

    def _emit_settings_changed(self, settings: dict) -> None:
        """Hook for connecting to automation engine."""
        pass

    # --- State transition methods called from main.py (GUI thread) ---

    def set_idle(self) -> None:
        """Set UI to IDLE state."""
        self.task_panel.set_idle()
        self.status_bar.showMessage("AutoExcel ready")

    def set_starting(self, instruction: str = "") -> None:
        """Set UI to STARTING state."""
        self.task_panel.set_starting()
        self.status_bar.showMessage(f"Starting task: {instruction}" if instruction else "Starting task...")

    def set_running(self, instruction: str = "") -> None:
        """Set UI to RUNNING state."""
        self.task_panel.set_running()
        self.status_bar.showMessage(f"Task running: {instruction}" if instruction else "Task running...")

    def set_pausing(self) -> None:
        """Set UI to PAUSING state."""
        self.task_panel.set_pausing()
        self.status_bar.showMessage("Pausing...")

    def set_paused(self) -> None:
        """Set UI to PAUSED state."""
        self.task_panel.set_paused()
        self.status_bar.showMessage("Task paused")

    def set_resuming(self) -> None:
        """Set UI to RESUMING state."""
        self.task_panel.set_resuming()
        self.status_bar.showMessage("Resuming...")

    def set_stopping(self) -> None:
        """Set UI to STOPPING state."""
        self.task_panel.set_stopping()
        self.status_bar.showMessage("Stopping...")

    def set_stopped(self) -> None:
        """Set UI to STOPPED state."""
        self.task_panel.set_stopped()
        self.status_bar.showMessage("Task stopped")

    def set_completed(self) -> None:
        """Set UI to COMPLETED state."""
        self.task_panel.set_completed()
        self.status_bar.showMessage("Task completed")

    def set_failed(self, error: str = "") -> None:
        """Set UI to FAILED state."""
        self.task_panel.set_failed()
        msg = f"Task failed: {error}" if error else "Task failed"
        self.status_bar.showMessage(msg)
        self.log_panel.error(msg)

    def set_progress_stage(self, stage: str, percent: float) -> None:
        """Update progress bar with a meaningful stage and percentage."""
        self.task_panel.set_progress_stage(stage, percent)
        self.status_bar.showMessage(f"{stage} ({int(percent)}%)")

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
        """Deprecated: use set_running() or set_idle() instead."""
        if running:
            self.set_running()
        else:
            self.set_idle()

    def set_task_paused(self, paused: bool) -> None:
        """Deprecated: use set_paused() or set_running() instead."""
        if paused:
            self.set_paused()
        else:
            self.set_running()

    def set_progress(self, value: int) -> None:
        """Deprecated: use set_progress_stage() instead."""
        self.task_panel.progress.setValue(value)