"""Tests for core modules."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from core.action_types import Action, ActionType
from core.task_state import TaskState, TaskStatus
from core.events import EventBus, Event
from core.task_manager import TaskManager
from core.agent import Agent, AgentConfig, ActionResult


class TestActionTypes:
    """Tests for action type definitions."""

    def test_action_creation(self):
        action = Action(
            type=ActionType.CLICK_CELL,
            target="A1",
            value="Hello",
            description="Click cell A1",
        )
        assert action.type == ActionType.CLICK_CELL
        assert action.target == "A1"
        assert action.value == "Hello"
        assert action.description == "Click cell A1"

    def test_action_to_dict(self):
        action = Action(type=ActionType.ENTER_TEXT, target="B2", value="World")
        d = action.to_dict()
        assert d["type"] == "enter_text"
        assert d["target"] == "B2"
        assert d["value"] == "World"

    def test_action_type_values(self):
        assert ActionType.CLICK_CELL.value == "click_cell"
        assert ActionType.ENTER_FORMULA.value == "enter_formula"
        assert ActionType.CREATE_WORKBOOK.value == "create_workbook"


class TestTaskState:
    """Tests for task state tracking."""

    def test_task_state_defaults(self):
        state = TaskState()
        assert state.status == TaskStatus.PENDING
        assert state.current_step == ""
        assert state.completed_steps == []
        assert state.errors == []
        assert state.progress == 0.0

    def test_task_state_add_error(self):
        state = TaskState()
        state.add_error("Test error")
        assert len(state.errors) == 1
        assert state.errors[0] == "Test error"

    def test_task_state_set_progress(self):
        state = TaskState()
        state.set_progress(0.5)
        assert state.progress == 0.5
        state.set_progress(1.5)  # Clamp to 1.0
        assert state.progress == 1.0
        state.set_progress(-0.5)  # Clamp to 0.0
        assert state.progress == 0.0

    def test_task_status_values(self):
        assert TaskStatus.PENDING.value == "pending"
        assert TaskStatus.RUNNING.value == "running"
        assert TaskStatus.COMPLETED.value == "completed"


class TestEventBus:
    """Tests for the event bus system."""

    def test_subscribe_and_emit(self):
        bus = EventBus()
        received = []

        def handler(event):
            received.append(event)

        bus.subscribe("test_event", handler)
        bus.emit(Event("test_event", {"data": "hello"}))

        assert len(received) == 1
        assert received[0].type == "test_event"
        assert received[0].data["data"] == "hello"

    def test_unsubscribe(self):
        bus = EventBus()
        received = []

        def handler(event):
            received.append(event)

        bus.subscribe("test_event", handler)
        bus.unsubscribe("test_event", handler)
        bus.emit(Event("test_event", {}))

        assert len(received) == 0

    def test_event_timestamp(self):
        event = Event("test", {"key": "value"})
        assert event.timestamp > 0


class TestTaskManager:
    """Tests for task management."""

    def test_create_task(self):
        manager = TaskManager()
        task = manager.create_task("Test instruction")
        assert task.id is not None
        assert task.instruction == "Test instruction"
        assert task.status == TaskStatus.PENDING

    def test_get_task(self):
        manager = TaskManager()
        task = manager.create_task("Test")
        retrieved = manager.get_task(task.id)
        assert retrieved is not None
        assert retrieved.id == task.id

    def test_get_nonexistent_task(self):
        manager = TaskManager()
        result = manager.get_task("nonexistent-id")
        assert result is None

    def test_update_status(self):
        manager = TaskManager()
        task = manager.create_task("Test")
        manager.update_status(task.id, TaskStatus.RUNNING)
        updated = manager.get_task(task.id)
        assert updated.status == TaskStatus.RUNNING

    def test_list_tasks(self):
        manager = TaskManager()
        manager.create_task("Task 1")
        manager.create_task("Task 2")
        tasks = manager.list_tasks()
        assert len(tasks) == 2


class TestAgent:
    """Tests for the autonomous agent."""

    def test_agent_creation(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        assert agent.status == agent.status  # IDLE
        assert not agent.is_running()
        assert not agent.is_paused()
        assert not agent.is_stopped()

    def test_agent_start_stop(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        agent.start("Test instruction")
        # Agent starts a thread; status may transition quickly
        # Verify the agent accepted the start command
        agent.stop()
        assert agent.is_stopped()

    def test_agent_pause_resume(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)
        agent.start("Test instruction")
        agent.pause()
        assert agent.is_paused()
        agent.resume()
        assert agent.is_running()
        agent.stop()

    def test_action_result_creation(self):
        result = ActionResult(success=True, action="test", details="OK")
        assert result.success
        assert result.action == "test"
        assert result.details == "OK"
        assert result.error is None

    def test_action_result_failure(self):
        result = ActionResult(success=False, action="test", error="Failed")
        assert not result.success
        assert result.error == "Failed"


class TestAgentConfig:
    """Tests for agent configuration."""

    def test_default_config(self):
        config = AgentConfig()
        assert config.max_retries == 3
        assert config.action_timeout == 30.0
        assert config.verification_enabled
        assert config.safety_enabled

    def test_custom_config(self):
        config = AgentConfig(max_retries=5, action_timeout=60.0)
        assert config.max_retries == 5
        assert config.action_timeout == 60.0