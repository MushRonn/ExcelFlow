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
from PySide6.QtCore import QObject, QTimer, Qt, Signal
from PySide6.QtWidgets import QApplication

_app = QApplication.instance() or QApplication(sys.argv)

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

    # Safety systems: use the shared global input_gate instances so
    # EmergencyStop and PauseController actually gate all automation.
    emergency_stop = input_gate.emergency_stop
    pause_controller = input_gate.pause_controller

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

    # Wire safety callbacks to agent
    emergency_stop.register_callback(lambda: print("EMERGENCY STOP TRIGGERED"))
    emergency_stop.register_callback(agent.stop)

    def _on_global_pause_toggle(paused: bool) -> None:
        print(f"{'Paused' if paused else 'Resumed'}")
        if paused:
            agent.pause()
        else:
            agent.resume()

    pause_controller.set_capture_predicate(lambda: agent.is_running() or agent.is_paused())
    pause_controller.register_callback(_on_global_pause_toggle)

    return agent


class KiloOAuthSignals(QObject):
    """Signals for cross-thread communication during Kilo OAuth flow."""

    oauth_completed = Signal(dict)
    oauth_error = Signal(str)


class TaskControlSignals(QObject):
    """Signals for cross-thread communication between the agent worker
    and the GUI. All UI updates are delivered via queued connections
    so they always execute on the GUI thread."""

    agent_idle = Signal()
    agent_starting = Signal(str)  # instruction
    agent_running = Signal(str)   # instruction
    agent_pausing = Signal()
    agent_paused = Signal()
    agent_resuming = Signal()
    agent_resumed = Signal()
    agent_stopping = Signal()
    agent_stopped = Signal()
    agent_completed = Signal(str)  # task_id
    agent_failed = Signal(str)     # error message
    progress_changed = Signal(str, float)  # stage, percent
    action_logged = Signal(str, str)       # message, level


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

    # Signal bridges for thread-safe GUI updates
    kilo_oauth_signals = KiloOAuthSignals()
    task_signals = TaskControlSignals()
    _oauth_in_progress = False

    def _on_kilo_oauth_completed(result: dict):
        """Handle successful OAuth completion on the GUI thread."""
        nonlocal _oauth_in_progress
        _oauth_in_progress = False
        if app.closingDown():
            return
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
        if app.closingDown():
            return
        window.log_message(f"Kilo OAuth connection failed: {error}", "ERROR")
        window.settings_panel.set_settings({
            "provider": "kilo",
            "kilo_connected": False,
        })

    kilo_oauth_signals.oauth_completed.connect(
        _on_kilo_oauth_completed, Qt.ConnectionType.QueuedConnection
    )
    kilo_oauth_signals.oauth_error.connect(
        _on_kilo_oauth_error, Qt.ConnectionType.QueuedConnection
    )

    # Connect agent events to task signals (marshaled to GUI thread via queued connection)
    def _on_agent_starting(event):
        task_signals.agent_starting.emit(event.data.get("instruction", ""))

    def _on_agent_started(event):
        task_signals.agent_running.emit(event.data.get("instruction", ""))

    def _on_agent_pausing(event):
        task_signals.agent_pausing.emit()

    def _on_agent_paused(event):
        task_signals.agent_paused.emit()

    def _on_agent_resuming(event):
        task_signals.agent_resuming.emit()

    def _on_agent_resumed(event):
        task_signals.agent_resumed.emit()

    def _on_agent_stopping(event):
        task_signals.agent_stopping.emit()

    def _on_agent_stopped(event):
        task_signals.agent_stopped.emit()

    def _on_task_completed(event):
        task_signals.agent_completed.emit(str(event.data.get("task_id", "")))

    def _on_agent_error(event):
        error = event.data.get("error", "Unknown error")
        task_signals.agent_failed.emit(error)

    def _on_progress_changed(event):
        stage = event.data.get("stage", "")
        percent = float(event.data.get("percent", 0.0))
        task_signals.progress_changed.emit(stage, percent)

    def _on_action_executed(event):
        result = event.data.get("result")
        if result:
            if result.success:
                task_signals.action_logged.emit(f"Action: {result.action} - OK", "INFO")
            else:
                task_signals.action_logged.emit(f"Action: {result.action} - {result.error}", "WARNING")

    # Connect agent event bus to signal bridges
    agent.event_bus.subscribe("agent_starting", _on_agent_starting)
    agent.event_bus.subscribe("agent_started", _on_agent_started)
    agent.event_bus.subscribe("agent_pausing", _on_agent_pausing)
    agent.event_bus.subscribe("agent_paused", _on_agent_paused)
    agent.event_bus.subscribe("agent_resuming", _on_agent_resuming)
    agent.event_bus.subscribe("agent_resumed", _on_agent_resumed)
    agent.event_bus.subscribe("agent_stopping", _on_agent_stopping)
    agent.event_bus.subscribe("agent_stopped", _on_agent_stopped)
    agent.event_bus.subscribe("task_completed", _on_task_completed)
    agent.event_bus.subscribe("agent_error", _on_agent_error)
    agent.event_bus.subscribe("progress_changed", _on_progress_changed)
    agent.event_bus.subscribe("action_executed", _on_action_executed)

    # Connect task signals to window methods (GUI thread)
    task_signals.agent_idle.connect(window.set_idle)
    task_signals.agent_starting.connect(window.set_starting)
    task_signals.agent_running.connect(window.set_running)
    task_signals.agent_pausing.connect(window.set_pausing)
    task_signals.agent_paused.connect(window.set_paused)
    task_signals.agent_resuming.connect(window.set_resuming)
    task_signals.agent_resumed.connect(window.set_running)
    task_signals.agent_stopping.connect(window.set_stopping)
    task_signals.agent_stopped.connect(window.set_stopped)
    task_signals.agent_completed.connect(lambda _: window.set_completed())
    task_signals.agent_failed.connect(window.set_failed)
    task_signals.progress_changed.connect(window.set_progress_stage)
    task_signals.action_logged.connect(window.log_message)

    # Connect UI signals to agent
    def on_task_start(instruction: str):
        """Handle Start Task from the UI."""
        window.log_message(f"Starting task: {instruction}")
        # Validate before starting
        if not instruction or not instruction.strip():
            window.log_message("Cannot start task with empty instruction", "ERROR")
            window.set_failed("Task instruction cannot be empty")
            return

        # Clear any previous emergency stop/pause when user explicitly starts a new task
        input_gate.emergency_stop.reset()
        input_gate.pause_controller.resume()

        success = agent.start(instruction)
        if not success:
            # agent.start() already emitted an error event; UI will be updated via signal
            window.log_message(f"Failed to start task: {instruction}", "ERROR")
        # UI state is now driven by agent events via task_signals

    def on_task_pause():
        """Handle Pause from the UI."""
        window.log_message("Pause requested")
        agent.pause()

    def on_task_resume():
        """Handle Resume from the UI."""
        window.log_message("Resume requested")
        agent.resume()

    def on_task_stop():
        """Handle Emergency Stop from the UI."""
        window.log_message("Emergency stop triggered")
        input_gate.emergency_stop.trigger()
        agent.stop()

    def on_settings_changed(settings: dict):
        nonlocal _oauth_in_progress
        action = settings.get("action")

        if action == "kilo_connect":
            if _oauth_in_progress:
                window.log_message("Kilo OAuth flow already in progress", "WARNING")
                return

            agent.reconfigure(provider_name="kilo", model=DEFAULT_MODEL_KILO)

            provider = agent.get_provider()

            if not hasattr(provider, "oauth_client"):
                window.log_message("Kilo provider not available", "ERROR")
                return

            _oauth_in_progress = True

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

        provider = settings.get("provider", DEFAULT_PROVIDER)
        model = settings.get("model")
        api_key = settings.get("api_key", "")

        agent.reconfigure(provider_name=provider, model=model, api_key=api_key)
        window.log_message(f"Settings updated: provider={provider}", "INFO")

    # Connect UI signals - note: task_panel emits pause_requested and resume_requested
    window.task_panel.start_requested.connect(on_task_start)
    window.task_panel.pause_requested.connect(on_task_pause)
    window.task_panel.resume_requested.connect(on_task_resume)
    window.task_panel.stop_requested.connect(on_task_stop)
    window.settings_panel.settings_changed.connect(on_settings_changed)

    # Set API keys in environment if provided via settings
    # (They should already be set via .env or environment variables)

    # Start global hotkey listeners (Ctrl+Alt+F12 emergency stop / F8 hook pause-resume)
    input_gate.emergency_stop.start_listener()
    input_gate.pause_controller.start_listener()
    if not input_gate.pause_controller.hook_installed:
        window.log_message(
            f"F8 hotkey hook unavailable: {input_gate.pause_controller.hook_error or 'unknown error'}",
            "WARNING",
        )

    def _on_about_to_quit():
        """Clean up hotkey listeners, active OAuth listener, and agent on shutdown."""
        input_gate.emergency_stop.stop_listener()
        input_gate.pause_controller.stop_listener()
        brain = getattr(agent, "_brain", None)
        provider = getattr(brain, "provider", None) if brain is not None else None
        if provider is not None and hasattr(provider, "oauth_client"):
            if hasattr(provider.oauth_client, "_shutdown_server"):
                provider.oauth_client._shutdown_server()
        agent.stop()

    app.aboutToQuit.connect(_on_about_to_quit)

    print("AutoExcel started successfully.")
    print("Safety: Ctrl+Alt+F12 = Emergency Stop, F8 = Pause/Resume")
    print("Window: AutoExcel remains visible during all automation. Chrome may become")
    print("        the foreground window for input, but AutoExcel stays open.")

    sys.exit(app.exec())


if __name__ == "__main__":
    main()