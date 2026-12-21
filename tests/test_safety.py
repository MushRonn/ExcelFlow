"""Tests for safety modules."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from safety.emergency_stop import EmergencyStop, EmergencyStopException
from safety.controller import PauseController
from safety.input_gate import input_gate, InputGate
from safety.focus_guard import focus_guard, FocusGuard
from safety.approvals import Approvals, ApprovalRequest, ApprovalResult, ApprovalType
from safety.action_validator import action_validator, ActionValidator
from core.action_types import Action, ActionType


class TestEmergencyStop:
    """Tests for emergency stop."""

    def test_emergency_stop_default(self):
        estop = EmergencyStop()
        assert not estop.is_stopped()

    def test_emergency_stop_trigger(self):
        estop = EmergencyStop()
        estop.trigger()
        assert estop.is_stopped()

    def test_emergency_stop_reset(self):
        estop = EmergencyStop()
        estop.trigger()
        estop.reset()
        assert not estop.is_stopped()

    def test_emergency_stop_callback(self):
        estop = EmergencyStop()
        callback_called = False

        def callback():
            nonlocal callback_called
            callback_called = True

        estop.register_callback(callback)
        estop.trigger()
        assert callback_called

    def test_emergency_stop_exception(self):
        with pytest.raises(EmergencyStopException):
            raise EmergencyStopException("Test")


class TestPauseController:
    """Tests for pause/resume controller."""

    def test_pause_default(self):
        pc = PauseController()
        assert not pc.is_paused()

    def test_pause_resume(self):
        pc = PauseController()
        pc.pause()
        assert pc.is_paused()
        pc.resume()
        assert not pc.is_paused()

    def test_pause_toggle(self):
        pc = PauseController()
        pc.toggle()
        assert pc.is_paused()
        pc.toggle()
        assert not pc.is_paused()


class TestInputGate:
    """Tests for input gate."""

    def test_input_gate_default(self):
        gate = InputGate()
        assert gate.is_input_allowed()

    def test_input_gate_emergency_stop(self):
        gate = InputGate()
        gate.emergency_stop.trigger()
        assert not gate.is_input_allowed()

    def test_input_gate_pause(self):
        gate = InputGate()
        gate.pause_controller.pause()
        assert not gate.is_input_allowed()

    def test_input_gate_enable_disable(self):
        gate = InputGate()
        gate.disable()
        assert not gate.is_input_allowed()
        gate.enable()
        assert gate.is_input_allowed()


class TestFocusGuard:
    """Tests for focus guard."""

    def test_focus_guard_creation(self):
        fg = FocusGuard()
        assert fg.target_window_title == "Chrome"

    def test_focus_guard_custom_title(self):
        fg = FocusGuard("Excel")
        assert fg.target_window_title == "Excel"


class TestApprovals:
    """Tests for approval system."""

    def test_approval_default_deny(self):
        approvals = Approvals()
        request = ApprovalRequest(
            type=ApprovalType.DELETE_WORKSHEET,
            target="Sheet1",
            description="Delete Sheet1",
        )
        result = approvals.request_approval(request)
        assert result == ApprovalResult.DENIED

    def test_approval_auto_approve(self):
        approvals = Approvals()
        request = ApprovalRequest(
            type=ApprovalType.DELETE_WORKSHEET,
            target="Sheet1",
            description="Delete Sheet1",
            auto_approve=True,
        )
        result = approvals.request_approval(request)
        assert result == ApprovalResult.APPROVED

    def test_approval_callback(self):
        approvals = Approvals()

        def callback(request):
            return ApprovalResult.APPROVED

        approvals.set_callback(callback)
        request = ApprovalRequest(
            type=ApprovalType.CLEAR_RANGE,
            target="A1:C10",
            description="Clear range",
        )
        result = approvals.request_approval(request)
        assert result == ApprovalResult.APPROVED

    def test_requires_approval(self):
        approvals = Approvals()
        assert approvals.requires_approval("delete_worksheet")
        assert approvals.requires_approval("clear_range")
        assert not approvals.requires_approval("enter_text")


class TestActionValidator:
    """Tests for action validator."""

    def test_validator_valid_action(self):
        validator = ActionValidator()
        action = Action(
            type=ActionType.ENTER_TEXT,
            target="A1",
            value="Hello",
        )
        is_valid, error = validator.validate(action)
        assert is_valid
        assert error == ""

    def test_validator_no_type(self):
        validator = ActionValidator()
        action = Action(type=None, target="A1")
        is_valid, error = validator.validate(action)
        assert not is_valid

    def test_validator_blocked_pattern(self):
        validator = ActionValidator()
        validator.add_blocked_pattern("delete")
        action = Action(
            type=ActionType.DELETE_WORKSHEET,
            target="Sheet1",
            description="Delete worksheet Sheet1",
        )
        is_valid, error = validator.validate(action)
        assert not is_valid