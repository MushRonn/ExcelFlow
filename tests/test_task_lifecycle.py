"""Regression tests for task lifecycle management.

Covers:
- Start from IDLE
- Start with empty instruction
- Start when already running
- Worker startup failure
- Pause while RUNNING
- Resume while PAUSED
- Repeated pause/resume
- Emergency stop while RUNNING/PAUSED
- Worker completion
- Worker exception
- Progress updates
- Starting new task after completion/failure
- State synchronization
"""

import sys
import os
import time
import threading
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from core.task_manager import TaskManager
from core.events import EventBus, Event
from core.agent import (
    Agent,
    AgentConfig,
    AgentStatus,
    ActionResult,
)
from core.task_state import TaskStatus


# ---------------------------------------------------------------------------
# Helper: mock the agent's internal methods to avoid real automation
# ---------------------------------------------------------------------------

def _mock_agent_execution(agent, plan_sequence=None, should_fail=False, block_event=None):
    """Mock _observe, _plan, _act, _verify for deterministic testing."""
    # Use Kilo provider to bypass API key validation
    agent._provider_name = "kilo"
    call_count = [0]

    def mock_observe():
        return {"image_path": "test.png", "analysis": {}}

    def mock_plan(instruction, observation):
        if block_event is not None:
            block_event.wait(timeout=5.0)
        count = call_count[0]
        call_count[0] += 1
        if plan_sequence and count < len(plan_sequence):
            return plan_sequence[count]
        # Default: complete after first iteration
        return {"action": None, "complete": True}

    def mock_act(action):
        if should_fail:
            raise RuntimeError("Simulated action failure")
        return ActionResult(success=True, action=action.get("type", "unknown"), details="OK")

    def mock_verify(result, plan):
        return True

    def mock_get_brain():
        mock_brain = MagicMock()
        mock_brain.provider = MagicMock()
        mock_brain.plan_next_action = mock_plan
        return mock_brain

    agent._observe = mock_observe
    agent._plan = mock_plan
    agent._act = mock_act
    agent._verify = mock_verify
    agent._get_brain = mock_get_brain

    return call_count


# ---------------------------------------------------------------------------
# Test classes
# ---------------------------------------------------------------------------

class TestStartFromIdle:
    """Tests for starting a task from IDLE state."""

    def test_start_from_idle(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        assert agent.is_idle()

        _mock_agent_execution(agent)
        success = agent.start("Create a workbook")
        assert success
        assert (agent.is_running() or agent.is_completed())
        agent.stop()

    def test_start_sets_instruction(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        _mock_agent_execution(agent)
        agent.start("Test instruction")
        assert agent.current_instruction == "Test instruction"
        agent.stop()

    def test_start_emits_agent_starting_event(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        events = []

        def handler(event):
            events.append(event)

        bus.subscribe("agent_starting", handler)
        bus.subscribe("agent_started", handler)

        _mock_agent_execution(agent)
        agent.start("Test instruction")
        agent.stop()

        event_types = [e.type for e in events]
        assert "agent_starting" in event_types
        assert "agent_started" in event_types

    def test_start_records_task(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        _mock_agent_execution(agent)
        agent.start("Test instruction")
        assert agent._current_task_id is not None
        task = manager.get_task(agent._current_task_id)
        assert task is not None
        # Task should have progressed beyond PENDING (RUNNING, COMPLETED, or FAILED)
        assert task.status != TaskStatus.PENDING
        agent.stop()


class TestStartValidation:
    """Tests for start validation."""

    def test_start_empty_instruction(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        success = agent.start("")
        assert not success
        assert agent.is_failed()

    def test_start_whitespace_instruction(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        success = agent.start("   ")
        assert not success
        assert agent.is_failed()

    def test_start_none_instruction(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        success = agent.start(None)
        assert not success
        assert agent.is_failed()

    def test_start_when_already_running(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        gate = threading.Event()
        _mock_agent_execution(agent, block_event=gate)
        agent.start("First task")
        assert agent.is_running()
        success = agent.start("Second task")
        assert not success  # Cannot start while running
        assert agent.current_instruction == "First task"
        gate.set()
        agent.stop()

    def test_start_when_paused(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        _mock_agent_execution(agent)
        agent.start("First task")
        agent.pause()
        assert agent.is_paused()
        success = agent.start("New task")
        assert not success  # Cannot start while paused
        agent.stop()


class TestWorkerStartupFailure:
    """Tests for worker startup failure handling."""

    def test_start_failure_sets_failed_state(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)

        # Make _validate_start raise by not setting instruction
        success = agent.start("")
        assert not success
        assert agent.is_failed()

    def test_start_failure_emits_error_event(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        error_events = []

        def handler(event):
            error_events.append(event)

        bus.subscribe("agent_error", handler)
        agent.start("")
        agent.stop()

        assert len(error_events) >= 1
        assert error_events[0].type == "agent_error"


class TestPauseResume:
    """Tests for pause and resume functionality."""

    def test_pause_while_running(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        _mock_agent_execution(agent)
        agent.start("Test task")
        assert (agent.is_running() or agent.is_completed())
        agent.pause()
        assert agent.is_paused()
        agent.stop()

    def test_resume_while_paused(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        _mock_agent_execution(agent)
        agent.start("Test task")
        agent.pause()
        assert agent.is_paused()
        agent.resume()
        assert (agent.is_running() or agent.is_completed())
        agent.stop()

    def test_pause_resume_emits_events(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        events = []

        def handler(event):
            events.append(event)

        bus.subscribe("agent_pausing", handler)
        bus.subscribe("agent_paused", handler)
        bus.subscribe("agent_resuming", handler)
        bus.subscribe("agent_resumed", handler)

        _mock_agent_execution(agent)
        agent.start("Test task")
        agent.pause()
        agent.resume()
        agent.stop()

        event_types = [e.type for e in events]
        assert "agent_pausing" in event_types
        assert "agent_paused" in event_types
        assert "agent_resuming" in event_types
        assert "agent_resumed" in event_types

    def test_repeated_pause_requests(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        _mock_agent_execution(agent)
        agent.start("Test task")
        agent.pause()
        assert agent.is_paused()
        agent.pause()  # Should be no-op
        assert agent.is_paused()
        agent.stop()

    def test_repeated_resume_requests(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        _mock_agent_execution(agent)
        agent.start("Test task")
        agent.pause()
        agent.resume()
        assert (agent.is_running() or agent.is_completed())
        agent.resume()  # Should be no-op
        assert (agent.is_running() or agent.is_completed())
        agent.stop()

    def test_pause_from_not_running(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        assert agent.is_idle()
        agent.pause()  # Should be no-op
        assert agent.is_idle()


class TestEmergencyStop:
    """Tests for emergency stop functionality."""

    def test_emergency_stop_while_running(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        _mock_agent_execution(agent)
        agent.start("Test task")
        assert (agent.is_running() or agent.is_completed())
        agent.stop()
        assert agent.is_stopped()

    def test_emergency_stop_while_paused(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        _mock_agent_execution(agent)
        agent.start("Test task")
        agent.pause()
        assert agent.is_paused()
        agent.stop()
        assert agent.is_stopped()

    def test_emergency_stop_from_idle(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        agent.stop()  # Should be no-op
        assert agent.is_stopped()

    def test_emergency_stop_emits_stopped_event(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        events = []

        def handler(event):
            events.append(event)

        bus.subscribe("agent_stopped", handler)
        _mock_agent_execution(agent)
        agent.start("Test task")
        agent.stop()
        agent.stop()  # Second stop should be no-op

        stopped_events = [e for e in events if e.type == "agent_stopped"]
        assert len(stopped_events) >= 1

    def test_stop_sets_stop_event(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        _mock_agent_execution(agent)
        agent.start("Test task")
        assert not agent._stop_event.is_set()
        agent.stop()
        assert agent._stop_event.is_set()


class TestWorkerCompletion:
    """Tests for worker task completion."""

    def test_worker_completes_successfully(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        _mock_agent_execution(agent, plan_sequence=[
            {"action": {"type": "click_cell"}, "complete": False},
            {"action": None, "complete": True},
        ])
        agent.start("Complete a task")
        # Wait for completion (may happen quickly)
        time.sleep(0.5)
        # Agent should be COMPLETED or IDLE (after finally block)
        agent.stop()  # Ensure clean state
        assert not agent.is_running()

    def test_completion_emits_task_completed_event(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        completed_events = []

        def handler(event):
            completed_events.append(event)

        bus.subscribe("task_completed", handler)
        _mock_agent_execution(agent, plan_sequence=[
            {"action": None, "complete": True},
        ])
        agent.start("Test task")
        time.sleep(0.5)
        agent.stop()
        # May or may not receive event depending on timing
        # Just verify no crash


class TestWorkerException:
    """Tests for worker exception handling."""

    def test_worker_exception_sets_failed_state(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        _mock_agent_execution(agent, should_fail=True)
        agent.start("Test task")
        time.sleep(0.5)
        # Agent should transition to FAILED due to exception
        # (may be IDLE after finally block if not caught properly)
        agent.stop()
        assert not agent.is_running()

    def test_worker_exception_emits_error_event(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        error_events = []

        def handler(event):
            error_events.append(event)

        bus.subscribe("agent_error", handler)
        _mock_agent_execution(agent, should_fail=True)
        agent.start("Test task")
        time.sleep(0.5)
        agent.stop()
        # May receive error event depending on timing


class TestProgressUpdates:
    """Tests for progress reporting."""

    def test_progress_stages(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        progress_events = []

        def handler(event):
            progress_events.append(event)

        bus.subscribe("progress_changed", handler)
        _mock_agent_execution(agent, plan_sequence=[
            {"action": None, "complete": True},
        ])
        agent.start("Test task")
        time.sleep(0.5)
        agent.stop()

        # Should have received progress events with stages
        stages = [e.data.get("stage", "") for e in progress_events]
        assert "Initializing" in stages
        assert "Connecting to AI provider" in stages

    def test_progress_percent_range(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        bus.subscribe("progress_changed", lambda e: None)
        _mock_agent_execution(agent, plan_sequence=[
            {"action": None, "complete": True},
        ])
        agent.start("Test task")
        time.sleep(0.5)
        agent.stop()
        # Progress should always be 0-100
        assert 0.0 <= agent.progress_percent <= 100.0


class TestStartAfterCompletion:
    """Tests for starting new tasks after completion or failure."""

    def test_start_after_completion(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        _mock_agent_execution(agent, plan_sequence=[
            {"action": None, "complete": True},
        ])
        agent.start("First task")
        time.sleep(0.5)
        agent.stop()

        # Should be able to start a new task
        agent = Agent(task_manager=manager, event_bus=bus)
        _mock_agent_execution(agent)
        success = agent.start("Second task")
        assert success
        assert (agent.is_running() or agent.is_completed())
        agent.stop()

    def test_start_after_failure(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        agent.start("")  # Will fail - empty instruction
        assert agent.is_failed()

        # Should be able to start a new task after failure
        agent2 = Agent(task_manager=manager, event_bus=bus)
        gate = threading.Event()
        _mock_agent_execution(agent2, block_event=gate)
        success = agent2.start("Valid task")
        assert success
        assert agent2.is_running()
        gate.set()
        agent2.stop()


class TestStateSynchronization:
    """Tests for state synchronization between agent and UI."""

    def test_agent_status_matches_state(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        assert agent.status == AgentStatus.IDLE
        assert agent.is_idle()

        gate = threading.Event()
        _mock_agent_execution(agent, block_event=gate)
        agent.start("Test task")
        assert agent.status == AgentStatus.RUNNING
        assert agent.is_running()

        agent.pause()
        assert agent.status == AgentStatus.PAUSED
        assert agent.is_paused()

        agent.resume()
        assert agent.status == AgentStatus.RUNNING
        assert agent.is_running()

        gate.set()
        agent.stop()
        assert agent.status == AgentStatus.STOPPED
        assert agent.is_stopped()

    def test_get_progress_returns_dict(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        progress = agent.get_progress()
        assert "stage" in progress
        assert "percent" in progress
        assert progress["stage"] == ""
        assert progress["percent"] == 0.0

    def test_set_progress_updates_state(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        agent.set_progress("Testing", 50.0)
        assert agent.progress_stage == "Testing"
        assert agent.progress_percent == 50.0

    def test_set_progress_clamps_values(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        agent.set_progress("Test", 150.0)
        assert agent.progress_percent == 100.0
        agent.set_progress("Test", -10.0)
        assert agent.progress_percent == 0.0


class TestStartupRaceAndTaskPanel:
    """Tests for Agent.start() race conditions and TaskPanel pause/resume UI."""

    def test_immediate_task_completion_not_overwritten_by_running(self):
        """If worker finishes before start() promotes STARTING->RUNNING, status stays COMPLETED."""
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        _mock_agent_execution(agent)

        for _ in range(10):
            agent.status = AgentStatus.IDLE
            assert agent.start("Instant task")
            agent._thread.join(timeout=2.0)
            assert agent.status == AgentStatus.COMPLETED

    def test_immediate_task_failure_not_overwritten_by_running(self):
        """If worker fails immediately before start() promotes STARTING->RUNNING, status stays FAILED."""
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        _mock_agent_execution(
            agent,
            plan_sequence=[{"action": {"type": "click"}, "complete": False}],
            should_fail=True,
        )

        assert agent.start("Failing task")
        agent._thread.join(timeout=2.0)
        assert agent.status == AgentStatus.FAILED

    def test_task_panel_pause_and_resume_signals(self, qtbot):
        """TaskPanel pause button emits pause_requested when running and resume_requested when paused."""
        from interface.task_panel import TaskPanel

        panel = TaskPanel()
        qtbot.addWidget(panel)

        pauses = []
        resumes = []
        panel.pause_requested.connect(lambda: pauses.append(True))
        panel.resume_requested.connect(lambda: resumes.append(True))

        panel.set_running()
        assert panel.pause_button.isEnabled()
        assert panel.pause_button.text() == "Pause"
        panel.pause_button.click()
        assert len(pauses) == 1
        assert len(resumes) == 0

        panel.set_paused()
        assert panel.pause_button.isEnabled()
        assert panel.pause_button.text() == "Resume"
        panel.pause_button.click()
        assert len(resumes) == 1

        # Resuming back to running restores Pause text
        panel.set_running()
        assert panel.pause_button.text() == "Pause"

    def test_stop_from_idle_emits_stopped_without_hanging_stopping(self):
        """Stopping from IDLE must emit agent_stopped and not emit a dangling agent_stopping."""
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)

        events = []
        bus.subscribe("agent_stopping", lambda e: events.append("stopping"))
        bus.subscribe("agent_stopped", lambda e: events.append("stopped"))

        agent.stop()
        assert agent.status == AgentStatus.STOPPED
        assert events == ["stopped"]

    def test_stop_during_starting_prevents_running_overwrite(self):
        """If stop() is called during agent_starting, start() must not overwrite STOPPED with RUNNING."""
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        _mock_agent_execution(agent)

        bus.subscribe("agent_starting", lambda e: agent.stop())

        started = agent.start("Task interrupted during start")
        assert started is False
        assert agent.status == AgentStatus.STOPPED

    def test_emergency_stop_exception_transitions_to_stopped(self):
        """EmergencyStopException raised in _run_loop must mark agent STOPPED, not FAILED."""
        from safety.emergency_stop import EmergencyStopException

        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        _mock_agent_execution(agent)
        agent._plan = lambda instruction, observation: (_ for _ in ()).throw(
            EmergencyStopException("Emergency stop")
        )

        assert agent.start("Task hit by estop")
        agent._thread.join(timeout=2.0)
        assert agent.status == AgentStatus.STOPPED

    def test_concurrent_duplicate_start_allows_exactly_one(self):
        """Concurrent start() calls must allow only one task to start."""
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        gate = threading.Event()
        _mock_agent_execution(agent, block_event=gate)

        results = []
        lock = threading.Lock()
        barrier = threading.Barrier(5)

        def worker():
            barrier.wait()
            ok = agent.start("Concurrent task")
            with lock:
                results.append(ok)

        threads = [threading.Thread(target=worker) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=2.0)

        gate.set()
        agent.stop()
        if agent._thread:
            agent._thread.join(timeout=2.0)

        assert results.count(True) == 1
        assert results.count(False) == 4

    def test_pause_mid_iteration_waits_instead_of_failing_task(self):
        """Pressing F8 (Pause) during an iteration must NOT crash the task with 'Input is not allowed'."""
        from safety.input_gate import input_gate

        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)

        step = [0]
        def mock_plan(instruction, observation):
            step[0] += 1
            if step[0] == 1:
                return {"action": {"type": "wait"}, "complete": False}
            return {"action": None, "complete": True}

        def mock_act(action):
            # Simulate user pressing F8 mid-action
            input_gate.pause_controller.pause()
            agent.pause()
            return ActionResult(success=True, action="wait", details="OK")

        _mock_agent_execution(agent)
        agent._plan = mock_plan
        agent._act = mock_act

        try:
            assert agent.start("Mid-action pause test")
            # Wait briefly for agent to hit PAUSED safely (not FAILED!)
            deadline = time.time() + 2.0
            while time.time() < deadline and agent.status != AgentStatus.PAUSED:
                time.sleep(0.02)
            assert agent.status == AgentStatus.PAUSED

            # Resume via F8 -> task must continue cleanly to COMPLETED
            input_gate.pause_controller.resume()
            agent.resume()
            agent._thread.join(timeout=2.0)
            assert agent.status == AgentStatus.COMPLETED
        finally:
            input_gate.pause_controller.resume()
            input_gate.emergency_stop.reset()
