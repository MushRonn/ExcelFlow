"""Integration tests for AutoExcel."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from core.task_manager import TaskManager
from core.events import EventBus
from core.agent import Agent, AgentConfig


class TestAgentIntegration:
    """Integration tests for the agent system."""

    def test_agent_full_lifecycle(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)

        # Start
        agent.start("Test task")
        # Agent thread may complete/error quickly without AI provider
        agent.stop()
        assert agent.is_stopped()

    def test_agent_pause_resume_cycle(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)

        agent.start("Test task")
        agent.pause()
        agent.resume()
        agent.stop()
        assert agent.is_stopped()

    def test_event_subscription(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus)

        events_received = []

        def handler(event):
            events_received.append(event)

        bus.subscribe("agent_started", handler)
        agent.start("Test task")
        agent.stop()

        assert len(events_received) == 1
        assert events_received[0].type == "agent_started"


class TestSafetyIntegration:
    """Integration tests for safety systems."""

    def test_emergency_stop_blocks_input(self):
        from safety.input_gate import input_gate
        from safety.emergency_stop import EmergencyStop

        # Save original state
        was_stopped = input_gate.emergency_stop.is_stopped()

        try:
            input_gate.emergency_stop.trigger()
            assert not input_gate.is_input_allowed()
        finally:
            input_gate.emergency_stop.reset()
            # Restore
            if not was_stopped:
                input_gate.emergency_stop.reset()


class TestFormulaIntegration:
    """Integration tests for formula generation."""

    def test_formula_engine_integration(self):
        from excel.formulas import FormulaEngine

        engine = FormulaEngine()
        formula = engine.build_formula("SUMIFS",
            sum_range="C1:C10",
            criteria_range1="A1:A10",
            criteria1="=\"Complete\"",
        )
        assert "=SUMIFS" in formula
        assert "C1:C10" in formula