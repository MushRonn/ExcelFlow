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


class AgentStatus(Enum):
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPED = "stopped"
    ERROR = "error"


@dataclass
class ActionResult:
    """Result of executing a single action."""
    success: bool
    action: str
    details: str = ""
    screenshot_before: Optional[str] = None
    screenshot_after: Optional[str] = None
    error: Optional[str] = None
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

    def start(self, instruction: str) -> bool:
        """Start executing a natural-language instruction."""
        if self.status == AgentStatus.RUNNING:
            return False

        self._stop_event.clear()
        self.status = AgentStatus.RUNNING
        self._thread = threading.Thread(target=self._run_loop, args=(instruction,), daemon=True)
        self._thread.start()
        self.event_bus.emit(Event("agent_started", {"instruction": instruction}))
        return True

    def pause(self) -> None:
        """Pause the agent."""
        self._pause_event.clear()
        self.status = AgentStatus.PAUSED
        self.event_bus.emit(Event("agent_paused", {}))

    def resume(self) -> None:
        """Resume the agent."""
        self._pause_event.set()
        self.status = AgentStatus.RUNNING
        self.event_bus.emit(Event("agent_resumed", {}))

    def stop(self) -> None:
        """Emergency stop - immediately halt all automation."""
        self._stop_event.set()
        self._pause_event.set()
        self.status = AgentStatus.STOPPED
        self.event_bus.emit(Event("agent_stopped", {}))

    def is_running(self) -> bool:
        return self.status == AgentStatus.RUNNING

    def is_paused(self) -> bool:
        return self.status == AgentStatus.PAUSED

    def is_stopped(self) -> bool:
        return self.status == AgentStatus.STOPPED

    def _run_loop(self, instruction: str) -> None:
        """Main observe-plan-act-verify loop."""
        try:
            task = self.task_manager.create_task(instruction)
            self.event_bus.emit(Event("task_created", {"task_id": task.id}))

            while not self._stop_event.is_set():
                self._pause_event.wait()  # blocks when paused

                if self._stop_event.is_set():
                    break

                # OBSERVE
                observation = self._observe()
                self.event_bus.emit(Event("observation", {"observation": observation}))

                # PLAN
                plan = self._plan(instruction, observation)
                self.event_bus.emit(Event("plan", {"plan": plan}))

                # ACT
                if plan.get("action"):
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

            self.status = AgentStatus.IDLE
            self.event_bus.emit(Event("task_completed", {"task_id": task.id}))
        except Exception as exc:  # noqa: BLE001
            self.status = AgentStatus.ERROR
            self.event_bus.emit(Event("agent_error", {"error": str(exc)}))

    def _observe(self) -> dict[str, Any]:
        """Capture and analyze current screen state."""
        from vision.screenshot import capture_screen
        from vision.screen_analyzer import analyze_screen

        image_path = capture_screen()
        analysis = analyze_screen(image_path)
        return {"image_path": image_path, "analysis": analysis}

    def _plan(self, instruction: str, observation: dict[str, Any]) -> dict[str, Any]:
        """Determine the next action based on observation."""
        from ai.brain import Brain

        brain = Brain()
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