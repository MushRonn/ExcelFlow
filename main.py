"""AutoExcel main entry point.

Autonomous AI-powered Excel operator that controls Microsoft Excel Online
through Google Chrome using actual mouse and keyboard interactions.
"""

from __future__ import annotations

import sys
import os
import threading
import webbrowser
from typing import Optional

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
from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QApplication

_app = QApplication(sys.argv)

from config import (
    ANTHROPIC_API_KEY,
    GEMINI_API_KEY,
    KILO_API_KEY,
    OPENAI_API_KEY,
    DEFAULT_PROVIDER,
    DEFAULT_MODEL_CLAUDE,
    DEFAULT_MODEL_GEMINI,
    DEFAULT_MODEL_KILO,
    DEFAULT_MODEL_OPENAI,
)
from core.task_manager import TaskManager
from core.events import EventBus
from core.agent import Agent, AgentConfig
from safety.emergency_stop import EmergencyStop
from safety.controller import PauseController
from safety.input_gate import input_gate
from safety.focus_guard import focus_guard
from interface.window import MainWindow


def _default_model_for_provider(provider_name: str) -> str:
    """Return the default model for a given provider."""
    defaults = {
        "anthropic": DEFAULT_MODEL_CLAUDE,
        "gemini": DEFAULT_MODEL_GEMINI,
        "kilo": DEFAULT_MODEL_KILO,
        "openai": DEFAULT_MODEL_OPENAI,
    }
    return defaults.get(provider_name, DEFAULT_MODEL_CLAUDE)


def create_app() -> QApplication:
    """Create and configure the Qt application."""
    from interface.styles import apply_styles

    apply_styles(_app)
    return _app


def create_agent(
    provider_name: str = DEFAULT_PROVIDER,
    model: Optional[str] = None,
    api_key: Optional[str] = None,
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

    # Resolve model default if not provided
    if model is None:
        model = _default_model_for_provider(provider_name)

    agent = Agent(
        task_manager=task_manager,
        event_bus=event_bus,
        config=config,
        provider_name=provider_name,
        model=model,
        api_key=api_key,
    )

    return agent


class KiloOAuthSignals(QObject):
    """Signals for cross-thread communication during Kilo OAuth flow.

    All GUI updates happen on the GUI thread via queued signal delivery.
    """

    oauth_completed = Signal(dict)
    oauth_error = Signal(str)


def _run_kilo_oauth_flow(provider, signals: KiloOAuthSignals) -> None:
    """Run the Kilo OAuth 2.1 flow in a background thread.

    Steps:
    1. Start the authorization flow to get the authorization URL and state.
    2. Open the URL in the user's default browser.
    3. Wait for the OAuth callback on the loopback listener.
    4. Exchange the authorization code for tokens.
    5. Emit a signal with the result (delivered to GUI thread via queued connection).
    """
    try:
        auth_url, state = provider.start_oauth_flow()
        webbrowser.open(auth_url)

        code = provider.oauth_client.wait_for_callback(state)
        token_data = provider.complete_oauth_flow(code)
        signals.oauth_completed.emit({"success": True, "token_data": token_data})
    except Exception as exc:  # noqa: BLE001
        signals.oauth_error.emit(str(exc))


def main() -> None:
    """Main entry point for AutoExcel."""
    app = create_app()

    # Create the main window
    window = MainWindow()
    window.show()

    # Create the agent with default provider
    agent = create_agent()

    # Kilo OAuth signal/slot bridge for thread-safe GUI updates
    kilo_oauth_signals = KiloOAuthSignals()
    _oauth_in_progress = False

    def _on_kilo_oauth_completed(result: dict):
        """Handle successful OAuth completion on the GUI thread."""
        nonlocal _oauth_in_progress
        _oauth_in_progress = False
        if result.get("success"):
            window.log_message("Kilo OAuth connection established", "SUCCESS")
            window.settings_panel.set_settings({
                "provider": "kilo",
                "model": DEFAULT_MODEL_KILO,
                "kilo_connected": True,
            })
        else:
            error = result.get("error", "Unknown error")
            window.log_message(f"Kilo OAuth connection failed: {error}", "ERROR")
            window.settings_panel.set_settings({
                "provider": "kilo",
                "kilo_connected": False,
            })

    def _on_kilo_oauth_error(error: str):
        """Handle OAuth error on the GUI thread."""
        nonlocal _oauth_in_progress
        _oauth_in_progress = False
        window.log_message(f"Kilo OAuth connection failed: {error}", "ERROR")
        window.settings_panel.set_settings({
            "provider": "kilo",
            "kilo_connected": False,
        })

    kilo_oauth_signals.oauth_completed.connect(_on_kilo_oauth_completed)
    kilo_oauth_signals.oauth_error.connect(_on_kilo_oauth_error)

    # Connect UI signals to agent
    def on_task_start(instruction: str):
        window.log_message(f"Starting task: {instruction}")
        agent.start(instruction)

    def on_task_pause():
        agent.pause()

    def on_task_stop():
        agent.stop()

    def on_settings_changed(settings: dict):
        nonlocal _oauth_in_progress
        action = settings.get("action")

        if action == "kilo_connect":
            if _oauth_in_progress:
                window.log_message("Kilo OAuth flow already in progress", "WARNING")
                return

            # Reconfigure agent to use Kilo provider with a valid Kilo model
            agent.reconfigure(provider_name="kilo", model=DEFAULT_MODEL_KILO)

            # Get the Kilo provider from the agent
            provider = agent.get_provider()

            if not hasattr(provider, "oauth_client"):
                window.log_message("Kilo provider not available", "ERROR")
                return

            _oauth_in_progress = True

            # Run OAuth flow in a background thread to avoid freezing the GUI
            thread = threading.Thread(
                target=_run_kilo_oauth_flow,
                args=(provider, kilo_oauth_signals),
                daemon=True,
            )
            thread.start()
            return

        if action == "kilo_disconnect":
            provider = agent.get_provider()
            if hasattr(provider, "disconnect"):
                provider.disconnect()
            agent.reconfigure(provider_name=DEFAULT_PROVIDER, model=DEFAULT_MODEL_CLAUDE)
            window.log_message("Kilo disconnected", "INFO")
            window.settings_panel.set_settings({
                "provider": DEFAULT_PROVIDER,
                "model": DEFAULT_MODEL_CLAUDE,
                "kilo_connected": False,
            })
            return

        # Regular settings change: provider, model, api_key
        provider = settings.get("provider", DEFAULT_PROVIDER)
        model = settings.get("model")
        api_key = settings.get("api_key", "")

        # Reconfigure the running agent without losing the current task
        agent.reconfigure(provider_name=provider, model=model, api_key=api_key)
        window.log_message(f"Settings updated: provider={provider}", "INFO")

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