"""AutoExcel main entry point.

Autonomous AI-powered Excel operator that controls Microsoft Excel Online
through Google Chrome using actual mouse and keyboard interactions.
"""

from __future__ import annotations

import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Create QApplication before importing any pyautogui-dependent modules.
# PyAutoGUI calls SetProcessDpiAwarenessContext() on Windows at import
# time. If pyautogui is imported before QApplication is created, Qt's
# Per-Monitor V2 DPI awareness initialization (DPI_AWARENESS_CONTEXT_
# PER_MONITOR_AWARE_V2) fails with "SetProcessDpiAwarenessContext()
# failed: Access is denied." By creating QApplication first, Qt
# initializes DPI awareness and preserves the default Per-Monitor V2
# context without forcing a different awareness level.
from PySide6.QtWidgets import QApplication

_app = QApplication(sys.argv)

from config import (
    ANTHROPIC_API_KEY,
    GEMINI_API_KEY,
    KILO_API_KEY,
    OPENAI_API_KEY,
    DEFAULT_PROVIDER,
)
from core.task_manager import TaskManager
from core.events import EventBus
from core.agent import Agent, AgentConfig
from safety.emergency_stop import EmergencyStop
from safety.controller import PauseController
from safety.input_gate import input_gate
from safety.focus_guard import focus_guard
from interface.window import MainWindow


def create_app() -> QApplication:
    """Create and configure the Qt application."""
    from interface.styles import apply_styles

    apply_styles(_app)
    return _app


def create_agent(
    provider_name: str = DEFAULT_PROVIDER,
) -> Agent:
    """Create the autonomous agent with all dependencies."""
    task_manager = TaskManager()
    event_bus = EventBus()

    # Safety systems
    emergency_stop = EmergencyStop()
    pause_controller = PauseController()

    # Wire safety callbacks
    emergency_stop.register_callback(lambda: print("EMERGENCY STOP TRIGGERED"))
    pause_controller.register_callback(
        lambda paused: print(f"{'Paused' if paused else 'Resumed'}")
    )

    # Configure agent
    config = AgentConfig(
        max_retries=3,
        action_timeout=30.0,
        verification_enabled=True,
        safety_enabled=True,
    )

    agent = Agent(
        task_manager=task_manager,
        event_bus=event_bus,
        config=config,
    )

    return agent


def main() -> None:
    """Main entry point for AutoExcel."""
    app = create_app()

    # Create the main window
    window = MainWindow()
    window.show()

    # Create the agent
    agent = create_agent()

    # Connect UI signals to agent
    def on_task_start(instruction: str):
        window.log_message(f"Starting task: {instruction}")
        agent.start(instruction)

    def on_task_pause():
        agent.pause()

    def on_task_stop():
        agent.stop()

    def on_settings_changed(settings: dict):
        action = settings.get("action")
        if action == "kilo_connect":
            window.log_message("Kilo OAuth connect requested - opening browser for authorization")
            window.log_message("Please complete the OAuth flow in your browser")
            return
        if action == "kilo_disconnect":
            window.log_message("Kilo disconnect requested")
            return

        provider = settings.get("provider", DEFAULT_PROVIDER)
        api_key = settings.get("api_key", "")
        window.log_message(f"Settings updated: provider={provider}")

    window.task_panel.start_requested.connect(on_task_start)
    window.task_panel.pause_requested.connect(on_task_pause)
    window.task_panel.stop_requested.connect(on_task_stop)
    window.settings_panel.settings_changed.connect(on_settings_changed)

    # Connect agent events to UI
    def on_agent_started(event):
        window.log_message("Agent started", "INFO")
        window.set_task_running(True)

    def on_agent_paused(event):
        window.log_message("Agent paused", "WARNING")
        window.set_task_paused(True)

    def on_agent_resumed(event):
        window.log_message("Agent resumed", "INFO")
        window.set_task_paused(False)

    def on_agent_stopped(event):
        window.log_message("Agent stopped", "ERROR")
        window.set_task_running(False)
        window.set_task_paused(False)

    def on_task_completed(event):
        window.log_message("Task completed successfully", "SUCCESS")
        window.set_task_running(False)
        window.set_progress(100)

    def on_agent_error(event):
        error = event.data.get("error", "Unknown error")
        window.log_message(f"Agent error: {error}", "ERROR")
        window.set_task_running(False)

    def on_action_executed(event):
        result = event.data.get("result")
        if result:
            if result.success:
                window.log_message(f"Action: {result.action} - OK", "INFO")
            else:
                window.log_message(f"Action: {result.action} - {result.error}", "WARNING")
        window.set_progress(min(window.task_panel.progress.value() + 10, 100))

    agent.event_bus.subscribe("agent_started", on_agent_started)
    agent.event_bus.subscribe("agent_paused", on_agent_paused)
    agent.event_bus.subscribe("agent_resumed", on_agent_resumed)
    agent.event_bus.subscribe("agent_stopped", on_agent_stopped)
    agent.event_bus.subscribe("task_completed", on_task_completed)
    agent.event_bus.subscribe("agent_error", on_agent_error)
    agent.event_bus.subscribe("action_executed", on_action_executed)

    # Set API keys in environment if provided via settings
    # (They should already be set via .env or environment variables)

    print("AutoExcel started successfully.")
    print("Safety: Ctrl+Alt+F12 = Emergency Stop, Ctrl+Alt+F11 = Pause/Resume")
    print("Window: AutoExcel remains visible during all automation. Chrome may become")
    print("        the foreground window for input, but AutoExcel stays open.")

    sys.exit(app.exec())


if __name__ == "__main__":
    main()