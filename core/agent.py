"""Core agent module for AutoExcel.

The Agent orchestrates the observe-plan-act-verify loop for autonomous
Excel Online operation.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Optional

from core.task_manager import TaskManager
from core.task_state import TaskState, TaskStatus
from core.events import EventBus, Event
from safety.emergency_stop import EmergencyStopException
from safety.input_gate import input_gate


class AgentStatus(Enum):
    IDLE = "idle"
    STARTING = "starting"
    RUNNING = "running"
    PAUSING = "pausing"
    PAUSED = "paused"
    RESUMING = "resuming"
    STOPPING = "stopping"
    STOPPED = "stopped"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class ActionResult:
    """Result of executing a single action."""
    success: bool
    action: str
    details: str = ""
    screenshot_before: Optional[str] = None
    screenshot_after: Optional[str] = None
    error: Optional[str] = None
    retry_count: int = 0
    timestamp: float = field(default_factory=time.time)


@dataclass
class AgentConfig:
    """Configuration for the autonomous agent."""
    max_retries: int = 3
    action_timeout: float = 30.0
    verification_enabled: bool = True
    safety_enabled: bool = True


class Agent:
    """Autonomous agent that drives Excel Online through observe-plan-act-verify."""

    def __init__(
        self,
        task_manager: TaskManager,
        event_bus: Optional[EventBus] = None,
        config: Optional[AgentConfig] = None,
        provider_name: Optional[str] = None,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
    ) -> None:
        self.task_manager = task_manager
        self.event_bus = event_bus or EventBus()
        self.config = config or AgentConfig()
        self.status = AgentStatus.IDLE
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._pause_event.set()  # not paused by default
        self._thread: Optional[threading.Thread] = None
        self._current_action: Optional[ActionResult] = None
        self._action_history: list[ActionResult] = []
        self._lock = threading.Lock()
        self._brain_lock = threading.Lock()
        self._provider_name = provider_name
        self._model = model
        self._api_key = api_key or ""
        self._brain: Optional[Any] = None
        self._progress_stage: str = ""
        self._progress_percent: float = 0.0
        self._current_instruction: Optional[str] = None
        self._current_task_id: Optional[str] = None

    @property
    def provider_name(self) -> Optional[str]:
        return self._provider_name

    @property
    def model(self) -> Optional[str]:
        return self._model

    @property
    def progress_stage(self) -> str:
        return self._progress_stage

    @property
    def progress_percent(self) -> float:
        return self._progress_percent

    @property
    def current_instruction(self) -> Optional[str]:
        return self._current_instruction

    def set_progress(self, stage: str, percent: float) -> None:
        """Update progress stage and percentage."""
        self._progress_stage = stage
        self._progress_percent = max(0.0, min(100.0, percent))
        self.event_bus.emit(Event("progress_changed", {
            "stage": self._progress_stage,
            "percent": self._progress_percent,
        }))

    def get_progress(self) -> dict[str, Any]:
        """Return current progress information."""
        return {
            "stage": self._progress_stage,
            "percent": self._progress_percent,
        }

    def _validate_start(self, instruction: str) -> None:
        """Validate that the agent can start a new task.

        Raises ValueError if validation fails. Caller should hold self._lock
        when checking status.
        """
        if not instruction or not instruction.strip():
            raise ValueError("Task instruction cannot be empty")

        if self.status in (
            AgentStatus.STARTING,
            AgentStatus.RUNNING,
            AgentStatus.PAUSING,
            AgentStatus.RESUMING,
            AgentStatus.STOPPING,
        ):
            raise ValueError("Agent is already running")

        if self.status == AgentStatus.PAUSED:
            raise ValueError("Agent is paused; resume or stop before starting a new task")

    def get_provider_info(self) -> dict[str, Any]:
        """Return the currently configured provider information."""
        return {
            "provider": self._provider_name,
            "model": self._model,
            "has_api_key": bool(self._api_key),
        }

    def reconfigure(
        self,
        provider_name: Optional[str] = None,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
    ) -> None:
        """Reconfigure the agent's AI provider.

        Safe to call while the agent is idle.  If the agent is running,
        the new configuration takes effect on the next planning cycle.
        """
        with self._brain_lock:
            changed = False
            if provider_name is not None and provider_name != self._provider_name:
                self._provider_name = provider_name
                changed = True
            if model is not None and model != self._model:
                self._model = model
                changed = True
            if api_key is not None and api_key != self._api_key:
                self._api_key = api_key or ""
                changed = True
            if changed:
                self._brain = None  # force rebuild on next plan cycle

    def _get_brain(self) -> Any:
        """Get or create the AI brain with the current provider configuration."""
        from ai.brain import Brain

        with self._brain_lock:
            if self._brain is None:
                self._brain = Brain(
                    provider_name=self._provider_name,
                    model=self._model,
                    api_key=self._api_key,
                )
            return self._brain

    def get_brain(self) -> Any:
        """Public accessor for the AI brain (creates it if needed)."""
        return self._get_brain()

    def get_provider(self) -> Any:
        """Return the configured AI provider (creates brain if needed)."""
        return self._get_brain().provider

    def start(self, instruction: str) -> bool:
        """Start executing a natural-language instruction.

        Returns True if the agent was started successfully, False otherwise.
        On failure, the agent transitions to FAILED state and emits an error event.
        """
        try:
            with self._lock:
                try:
                    self._validate_start(instruction)
                except ValueError as exc:
                    rejection_error = str(exc)
                    # Only mark FAILED when starting from IDLE with an invalid
                    # instruction; never overwrite an active, paused, completed,
                    # or failed state on a rejected/duplicate start.
                    if self.status == AgentStatus.IDLE:
                        self.status = AgentStatus.FAILED
                else:
                    rejection_error = None
                    self._current_instruction = instruction.strip()
                    self._current_task_id = None
                    self._progress_stage = "Initializing"
                    self._progress_percent = 0.0
                    self.status = AgentStatus.STARTING
                    self._stop_event.clear()
                    self._pause_event.set()  # ensure not paused
                    worker = threading.Thread(target=self._run_loop, args=(instruction,), daemon=True)
                    self._thread = worker

            if rejection_error is not None:
                self.event_bus.emit(Event("agent_error", {
                    "error": rejection_error,
                    "instruction": instruction,
                }))
                return False

            self.event_bus.emit(Event("agent_starting", {
                "instruction": self._current_instruction,
            }))

            with self._lock:
                if self._stop_event.is_set() or self.status != AgentStatus.STARTING:
                    return False
                self.status = AgentStatus.RUNNING

            self.event_bus.emit(Event("agent_started", {
                "instruction": self._current_instruction,
            }))

            worker.start()
            return True
        except Exception as exc:  # noqa: BLE001
            with self._lock:
                self.status = AgentStatus.FAILED
            self.event_bus.emit(Event("agent_error", {
                "error": str(exc),
                "instruction": instruction,
            }))
            return False

    def pause(self) -> None:
        """Request a pause from the agent.

        Transitions through PAUSING state. The worker thread will reach
        PAUSED state at its next safe stopping point.
        """
        with self._lock:
            if self.status in (
                AgentStatus.IDLE,
                AgentStatus.STOPPED,
                AgentStatus.PAUSED,
            ):
                return
            self.status = AgentStatus.PAUSING

        self.event_bus.emit(Event("agent_pausing", {}))
        self._pause_event.clear()
        with self._lock:
            if self.status == AgentStatus.PAUSING:
                self.status = AgentStatus.PAUSED
        self.event_bus.emit(Event("agent_paused", {}))

    def resume(self) -> None:
        """Release the pause condition and resume execution.

        Transitions through RESUMING state.
        """
        with self._lock:
            if self.status != AgentStatus.PAUSED:
                return
            self.status = AgentStatus.RESUMING

        self.event_bus.emit(Event("agent_resuming", {}))
        self._pause_event.set()
        with self._lock:
            if self.status == AgentStatus.RESUMING:
                self.status = AgentStatus.RUNNING
        self.event_bus.emit(Event("agent_resumed", {}))

    def stop(self) -> None:
        """Emergency stop - immediately halt all automation.

        Signals the worker thread to stop and transitions to STOPPED.
        The worker thread will exit on its next loop iteration.
        Can be called from any state including IDLE.
        """
        with self._lock:
            was_stopped = self.status in (AgentStatus.IDLE, AgentStatus.STOPPED)
            self.status = AgentStatus.STOPPING

        if not was_stopped:
            self.event_bus.emit(Event("agent_stopping", {}))

        self._stop_event.set()
        self._pause_event.set()  # unblock if paused
        with self._lock:
            self.status = AgentStatus.STOPPED
        self.event_bus.emit(Event("agent_stopped", {}))

    def is_running(self) -> bool:
        return self.status == AgentStatus.RUNNING

    def is_paused(self) -> bool:
        return self.status == AgentStatus.PAUSED

    def is_stopped(self) -> bool:
        return self.status == AgentStatus.STOPPED

    def is_starting(self) -> bool:
        return self.status == AgentStatus.STARTING

    def is_pausing(self) -> bool:
        return self.status == AgentStatus.PAUSING

    def is_resuming(self) -> bool:
        return self.status == AgentStatus.RESUMING

    def is_stopping(self) -> bool:
        return self.status == AgentStatus.STOPPING

    def is_completed(self) -> bool:
        return self.status == AgentStatus.COMPLETED

    def is_failed(self) -> bool:
        return self.status == AgentStatus.FAILED

    def is_idle(self) -> bool:
        return self.status == AgentStatus.IDLE

    def _run_loop(self, instruction: str) -> None:
        """Main observe-plan-act-verify loop.

        Reports progress stages and handles pause/stop signals between phases.
        """
        try:
            # Phase 1: Initialize
            self.set_progress("Initializing", 5.0)
            task = self.task_manager.create_task(instruction)
            self._current_task_id = task.id
            self.event_bus.emit(Event("task_created", {"task_id": task.id}))
            self.task_manager.update_status(task.id, TaskStatus.RUNNING)

            # Phase 2: Connect to AI provider
            self.set_progress("Connecting to AI provider", 10.0)
            # Validate provider configuration before creating brain
            if self._provider_name != "kilo" and not self._api_key:
                raise ValueError(
                    f"No API key configured for provider '{self._provider_name}'. "
                    f"Set the appropriate environment variable."
                )
            brain = self._get_brain()
            if brain is None or brain.provider is None:
                raise RuntimeError("Failed to initialize AI provider")

            # Phase 3: Open Chrome and navigate to Excel Online
            self.set_progress("Opening Chrome", 20.0)
            self._pause_event.wait()  # check pause before automation
            if self._stop_event.is_set():
                self._finalize_stopped()
                return

            self.set_progress("Navigating to Excel Online", 30.0)

            iteration = 0
            while not self._stop_event.is_set():
                self._pause_event.wait()  # blocks when paused

                if self._stop_event.is_set():
                    self._finalize_stopped()
                    return

                iteration += 1

                # OBSERVE
                self.set_progress("Capturing screen", 40.0)
                observation = self._observe()
                self.event_bus.emit(Event("observation", {"observation": observation}))

                # PLAN
                self.set_progress("Planning next action", 50.0)
                plan = self._plan(instruction, observation)
                self.event_bus.emit(Event("plan", {"plan": plan}))

                # ACT
                if plan.get("action"):
                    self.set_progress("Executing action", 70.0)
                    result = self._act(plan["action"])
                    self._record_action(result)
                    self.event_bus.emit(Event("action_executed", {"result": result}))

                    # VERIFY
                    if self.config.verification_enabled:
                        verified = self._verify(result, plan)
                        if not verified and result.retry_count < self.config.max_retries:
                            self.event_bus.emit(Event("verification_failed", {"result": result}))
                            continue

                # Check if task is complete
                if plan.get("complete", False):
                    break

                # Safety check between iterations:
                # Emergency stop aborts cleanly; pause blocks safely instead of raising FAILED.
                input_gate.emergency_stop.check_and_raise()
                if input_gate.pause_controller.is_paused() or not self._pause_event.is_set():
                    self._pause_event.wait()
                    if self._stop_event.is_set():
                        self._finalize_stopped()
                        return
                    input_gate.emergency_stop.check_and_raise()
                if not input_gate.is_input_allowed():
                    input_gate.check_and_raise()

            if not self._stop_event.is_set():
                with self._lock:
                    self.status = AgentStatus.COMPLETED
                self.task_manager.update_status(self._current_task_id, TaskStatus.COMPLETED)
                self.set_progress("Completed", 100.0)
                self.event_bus.emit(Event("task_completed", {"task_id": self._current_task_id}))
        except EmergencyStopException:
            self._finalize_stopped()
        except Exception as exc:  # noqa: BLE001
            with self._lock:
                self.status = AgentStatus.FAILED
            self.task_manager.update_status(self._current_task_id, TaskStatus.FAILED)
            self.event_bus.emit(Event("agent_error", {
                "error": str(exc),
                "task_id": self._current_task_id,
            }))
        finally:
            # Ensure we're not left in RUNNING state if the loop exits
            with self._lock:
                if self.status not in (AgentStatus.STOPPED, AgentStatus.COMPLETED, AgentStatus.FAILED, AgentStatus.PAUSED):
                    self.status = AgentStatus.IDLE

    def _finalize_stopped(self) -> None:
        """Transition to STOPPED state after stop signal."""
        with self._lock:
            self.status = AgentStatus.STOPPED
        self.task_manager.update_status(self._current_task_id, TaskStatus.CANCELLED)
        self.event_bus.emit(Event("agent_stopped", {}))

    def _observe(self) -> dict[str, Any]:
        """Capture and analyze current screen state."""
        from vision.screenshot import capture_screen
        from vision.screen_analyzer import analyze_screen

        image_path = capture_screen()
        analysis = analyze_screen(image_path)
        return {"image_path": image_path, "analysis": analysis}

    def _plan(self, instruction: str, observation: dict[str, Any]) -> dict[str, Any]:
        """Determine the next action based on observation."""
        brain = self._get_brain()
        plan = brain.plan_next_action(instruction, observation)
        return plan

    def _act(self, action: dict[str, Any]) -> ActionResult:
        """Execute a planned action."""
        from automation.actions import ActionExecutor

        executor = ActionExecutor()
        result = executor.execute(action)
        self._current_action = result
        return result

    def _verify(self, result: ActionResult, plan: dict[str, Any]) -> bool:
        """Verify that the action produced the expected result."""
        from verification.observer import verify_action

        return verify_action(result, plan)

    def _record_action(self, result: ActionResult) -> None:
        with self._lock:
            self._action_history.append(result)

    def get_action_history(self) -> list[ActionResult]:
        with self._lock:
            return list(self._action_history)