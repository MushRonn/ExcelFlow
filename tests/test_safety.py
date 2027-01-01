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


class TestPhase2SafetyRegressions:
    """Regression tests from Phase 2 independent code review."""

    def test_emergency_stop_listener_starts_and_stops_cleanly(self):
        """Listener thread exits cleanly and never synthesizes pyautogui key presses."""
        from unittest.mock import patch

        estop = EmergencyStop()
        with patch("safety.emergency_stop._is_hotkey_pressed", return_value=False):
            estop.start_listener()
            assert estop._listener_thread is not None
            assert estop._listener_thread.is_alive()
            estop.stop_listener()
            assert estop._listener_thread is None
            assert not estop._running

    def test_pause_listener_starts_and_stops_cleanly(self):
        """PauseController WH_KEYBOARD_LL hook thread starts and exits cleanly."""
        pc = PauseController()
        pc.start_listener()
        assert pc._listener_thread is not None or pc.hook_error is not None
        pc.stop_listener()
        assert pc._listener_thread is None
        assert not pc._running
        assert not pc.hook_installed

    def test_action_executor_does_not_retry_on_emergency_stop(self):
        """EmergencyStopException must halt execution immediately with retry_count == 0."""
        from unittest.mock import patch
        from automation.actions import ActionExecutor

        executor = ActionExecutor()
        with patch("automation.actions.input_gate.check_and_raise", side_effect=EmergencyStopException("Stopped")):
            result = executor.execute({"type": "click_cell", "target": "A1", "max_retries": 3})

        assert not result.success
        assert result.retry_count == 0
        assert "Stopped" in (result.error or "")

    def test_focus_guard_blocks_non_chrome_window(self):
        """FocusGuard rejects input when an unintended window is focused."""
        from unittest.mock import patch

        fg = FocusGuard("Chrome")
        with patch.object(fg, "get_active_window_title", return_value="Notepad"):
            assert fg.is_chrome_focused() is False
            assert fg.verify_focus(require_chrome=True) is False
        with patch.object(fg, "get_active_window_title", return_value="Excel - Google Chrome"):
            assert fg.is_chrome_focused() is True
            assert fg.verify_focus(require_chrome=True) is True


class TestStrictExcelFocusGuard:
    """Regression tests for Phase 3.1 strict Excel focus validation."""

    @pytest.mark.parametrize(
        "title",
        [
            "Book1.xlsx - Excel - Google Chrome",
            "AutoExcel_Test - Excel - Google Chrome",
            "Book1.xlsx - Microsoft Excel Online - Google Chrome",
            "Payroll - Excel for the web - Google Chrome",
            "Microsoft Excel - Google Chrome",
        ],
    )
    def test_excel_online_titles_allowed(self, title):
        from unittest.mock import patch

        fg = FocusGuard()
        with patch.object(fg, "get_active_window_title", return_value=title):
            assert fg.is_chrome_focused() is True
            assert fg.is_excel_online_focused() is True
            assert fg.is_excel_focused() is True
            assert fg.verify_focus(require_excel=True) is True

    @pytest.mark.parametrize(
        "title",
        [
            "Facebook - Google Chrome",
            "Google - Google Chrome",
            "How to use excel - YouTube - Google Chrome",
            "excel - Google Search - Google Chrome",
        ],
    )
    def test_non_excel_chrome_tabs_rejected(self, title):
        from unittest.mock import patch

        fg = FocusGuard()
        with patch.object(fg, "get_active_window_title", return_value=title):
            assert fg.is_chrome_focused() is True
            assert fg.is_excel_online_focused() is False
            assert fg.is_excel_focused() is False
            assert fg.verify_focus(require_excel=True) is False

    @pytest.mark.parametrize("title", ["Book1.xlsx - Excel", "AutoExcel_Test - Microsoft Excel"])
    def test_desktop_excel_titles_allowed(self, title):
        from unittest.mock import patch

        fg = FocusGuard()
        with patch.object(fg, "get_active_window_title", return_value=title):
            assert fg.is_excel_online_focused() is False
            assert fg.is_excel_desktop_focused() is True
            assert fg.is_excel_focused() is True
            assert fg.verify_focus(require_excel=True) is True

    @pytest.mark.parametrize("title", ["Notepad", "Visual Studio Code", "", "   "])
    def test_unrelated_or_empty_window_fails_closed(self, title):
        from unittest.mock import patch

        fg = FocusGuard()
        with patch.object(fg, "get_active_window_title", return_value=title):
            assert fg.is_chrome_focused() is False
            assert fg.is_excel_online_focused() is False
            assert fg.is_excel_desktop_focused() is False
            assert fg.is_excel_focused() is False
            assert fg.verify_focus(require_excel=True) is False

    def test_keyboard_and_mouse_block_when_facebook_focused(self):
        from unittest.mock import patch
        from automation.keyboard import KeyboardController
        from automation.mouse import MouseController

        kb = KeyboardController()
        mouse = MouseController()

        with patch("automation.keyboard.focus_guard.get_active_window_title", return_value="Facebook - Google Chrome"), \
             patch("automation.keyboard.input_gate.check_and_raise"), \
             patch("automation.keyboard.pyautogui.write") as mock_write:
            with pytest.raises(RuntimeError, match="Excel is not focused"):
                kb.type_text("secret")
            mock_write.assert_not_called()

        with patch("automation.mouse.focus_guard.get_active_window_title", return_value="Facebook - Google Chrome"), \
             patch("automation.mouse.input_gate.check_and_raise"), \
             patch("automation.mouse.pyautogui.click") as mock_click:
            with pytest.raises(RuntimeError, match="Excel is not focused"):
                mouse.click(100, 100)
            mock_click.assert_not_called()

    def test_hotkey_listener_edge_triggers_stop_and_pause(self):
        """Controlled test verifying Ctrl+Alt+F12 triggers stop and F8 suppresses/toggles pause."""
        import time
        from unittest.mock import patch

        # Emergency stop: false -> true -> true (only triggers once)
        estop = EmergencyStop()
        triggers = []
        estop.register_callback(lambda: triggers.append(True))
        seq = iter([False, True, True, False])
        with patch("safety.emergency_stop._is_hotkey_pressed", side_effect=lambda _: next(seq, False)):
            estop.start_listener()
            time.sleep(0.25)
            estop.stop_listener()
        assert estop.is_stopped() is True
        assert len(triggers) == 1

        # Pause/Resume (F8): keydown suppresses + toggles once, held repeat suppresses without toggle,
        # keyup suppresses and resets hold, next keydown resumes.
        from safety.controller import _VK_F8, _WM_KEYDOWN, _WM_KEYUP

        pc = PauseController(should_capture=lambda: True)
        assert pc.handle_key_event(_VK_F8, _WM_KEYDOWN, modifier_held=False) is True
        assert pc._toggle_event.is_set()
        pc._toggle_event.clear()
        pc.toggle()
        assert pc.is_paused() is True

        # Held key repeat: still suppressed, must NOT toggle again
        assert pc.handle_key_event(_VK_F8, _WM_KEYDOWN, modifier_held=False) is True
        assert not pc._toggle_event.is_set()
        assert pc.is_paused() is True

        # Key release: suppressed, clears held flag
        assert pc.handle_key_event(_VK_F8, _WM_KEYUP, modifier_held=False) is True
        assert pc._f8_held is False

        # Second F8 press resumes
        assert pc.handle_key_event(_VK_F8, _WM_KEYDOWN, modifier_held=False) is True
        assert pc._toggle_event.is_set()
        pc.toggle()
        assert pc.is_paused() is False

    @pytest.mark.parametrize("action_type", ["press_key", "hotkey", "scroll"])
    def test_action_executor_blocks_all_input_actions_without_excel_focus(self, action_type):
        from unittest.mock import patch
        from automation.actions import ActionExecutor

        executor = ActionExecutor()
        with patch("automation.actions.input_gate.check_and_raise"), \
             patch("automation.actions.focus_guard.is_excel_focused", return_value=False):
            result = executor.execute({"type": action_type, "value": "enter", "max_retries": 0})

        assert not result.success
        assert "Excel window is not focused" in (result.error or "")

    def test_resume_after_emergency_stop_does_not_restart_agent(self):
        from core.task_manager import TaskManager
        from core.events import EventBus
        from core.agent import Agent, AgentStatus

        agent = Agent(task_manager=TaskManager(), event_bus=EventBus())
        agent.stop()
        assert agent.status == AgentStatus.STOPPED
        agent.resume()
        assert agent.status == AgentStatus.STOPPED

    def test_explicit_workbook_name_allows_only_exact_excel_online_tab(self):
        """excel.cloud.microsoft titles Chrome '<WorkbookName> - Google Chrome'."""
        from unittest.mock import patch

        fg = FocusGuard()
        # Without explicit workbook name, rejected safely
        with patch.object(fg, "get_active_window_title", return_value="AutoExcel_Test - Google Chrome"):
            assert fg.is_excel_online_focused() is False

        fg.set_active_workbook("AutoExcel_Test")
        with patch.object(fg, "get_active_window_title", return_value="AutoExcel_Test - Google Chrome"):
            assert fg.is_excel_online_focused() is True
            assert fg.is_excel_focused() is True

        # Unrelated tabs and other workbook names remain rejected
        for other in (
            "Facebook - Google Chrome",
            "PersonalBudget - Google Chrome",
            "AutoExcel_Test_Copy - Google Chrome",
            "AutoExcel_Test - YouTube - Google Chrome",
        ):
            with patch.object(fg, "get_active_window_title", return_value=other):
                assert fg.is_excel_online_focused() is False
                assert fg.is_excel_focused() is False

        fg.clear_active_workbook()
        with patch.object(fg, "get_active_window_title", return_value="AutoExcel_Test - Google Chrome"):
            assert fg.is_excel_online_focused() is False

    def test_pause_resume_shortcut_is_f8(self):
        """Pause/Resume shortcut is configured as F8 (VK_F8=0x77); Emergency Stop remains F12."""
        from config import EMERGENCY_STOP_KEY, PAUSE_RESUME_KEY
        from safety.controller import _VK_F8

        assert PAUSE_RESUME_KEY == "f8"
        assert EMERGENCY_STOP_KEY == "ctrl+alt+f12"
        assert _VK_F8 == 0x77
        assert PauseController().hotkey == "f8"
        assert EmergencyStop().hotkey == "ctrl+alt+f12"

    def test_f8_passes_through_when_not_capturing_or_modified_or_injected(self):
        """F8 must pass through when AutoExcel shouldn't capture, modifier is held, or key is injected."""
        from safety.controller import _LLKHF_INJECTED, _VK_F8, _WM_KEYDOWN, _WM_KEYUP

        # Not capturable (e.g., IDLE/STOPPED/COMPLETED)
        pc_idle = PauseController(should_capture=lambda: False)
        assert pc_idle.handle_key_event(_VK_F8, _WM_KEYDOWN, modifier_held=False) is False
        assert pc_idle.handle_key_event(_VK_F8, _WM_KEYUP, modifier_held=False) is False
        assert not pc_idle._toggle_event.is_set()

        # Modifier held (e.g., Ctrl+F8 / Alt+F8)
        pc_active = PauseController(should_capture=lambda: True)
        assert pc_active.handle_key_event(_VK_F8, _WM_KEYDOWN, modifier_held=True) is False
        assert not pc_active._toggle_event.is_set()

        # Injected/synthetic key event
        assert pc_active.handle_key_event(_VK_F8, _WM_KEYDOWN, flags=_LLKHF_INJECTED, modifier_held=False) is False
        assert not pc_active._toggle_event.is_set()

        # Non-F8 key passes straight through
        assert pc_active.handle_key_event(0x41, _WM_KEYDOWN, modifier_held=False) is False

    def test_f8_hook_failure_reports_error_safely(self):
        """If SetWindowsHookExW fails, hook_installed is False and hook_error is set."""
        from unittest.mock import MagicMock, patch

        fake_user32 = MagicMock()
        fake_user32.SetWindowsHookExW.return_value = 0
        fake_kernel32 = MagicMock()
        fake_kernel32.GetCurrentThreadId.return_value = 1234

        pc = PauseController()
        with patch("safety.controller.sys.platform", "win32"), \
             patch("safety.controller.ctypes.windll.user32", fake_user32), \
             patch("safety.controller.ctypes.windll.kernel32", fake_kernel32), \
             patch("safety.controller.ctypes.GetLastError", return_value=5):
            pc.start_listener()
            assert pc.hook_installed is False
            assert "SetWindowsHookExW failed" in (pc.hook_error or "")
            pc.stop_listener()

    def test_pause_hotkey_toggles_agent_and_cannot_restart_stopped_task(self):
        """F8 pauses active task, resumes paused task, and cannot restart a stopped/completed task."""
        import threading
        from core.task_manager import TaskManager
        from core.events import EventBus
        from core.agent import Agent, AgentStatus

        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus, provider_name="kilo")
        gate = threading.Event()

        def mock_observe():
            return {"image_path": "test.png", "analysis": {}}

        def mock_plan(instruction, observation):
            gate.wait(timeout=5.0)
            return {"action": None, "complete": True}

        agent._observe = mock_observe
        agent._plan = mock_plan
        agent._get_brain = lambda: type("B", (), {"provider": object(), "plan_next_action": mock_plan})()

        pc = PauseController()
        pc.register_callback(lambda paused: agent.pause() if paused else agent.resume())

        assert agent.start("Hotkey test")
        assert agent.status == AgentStatus.RUNNING

        # 1. Pause active task
        pc.toggle()
        assert agent.status == AgentStatus.PAUSED

        # 2. Resume paused task
        pc.toggle()
        assert agent.status == AgentStatus.RUNNING

        # 3. Stop task (Emergency Stop)
        agent.stop()
        gate.set()
        agent._thread.join(timeout=2.0)
        assert agent.status == AgentStatus.STOPPED

        # 4. Toggle pause/resume must NOT restart stopped task
        pc.toggle()
        pc.toggle()
        assert agent.status == AgentStatus.STOPPED

    def test_two_consecutive_f8_presses_pause_then_resume_agent(self):
        """Two consecutive F8 presses (down/up, down/up) transition RUNNING -> PAUSED -> RUNNING."""
        import threading
        import time
        from core.task_manager import TaskManager
        from core.events import EventBus
        from core.agent import Agent, AgentStatus
        from safety.controller import _VK_F8, _WM_KEYDOWN, _WM_KEYUP

        manager = TaskManager()
        bus = EventBus()
        agent = Agent(task_manager=manager, event_bus=bus, provider_name="kilo")
        gate = threading.Event()
        transitions = []
        bus.subscribe("agent_paused", lambda e: transitions.append("PAUSED"))
        bus.subscribe("agent_resumed", lambda e: transitions.append("RESUMED"))

        def mock_plan(instruction, observation):
            gate.wait(timeout=5.0)
            return {"action": None, "complete": True}

        agent._observe = lambda: {"image_path": "", "analysis": {}}
        agent._plan = mock_plan
        agent._get_brain = lambda: type("B", (), {"provider": object(), "plan_next_action": mock_plan})()

        pc = PauseController(should_capture=lambda: agent.is_running() or agent.is_paused())
        pc.register_callback(lambda paused: agent.pause() if paused else agent.resume())
        pc.start_listener()
        try:
            assert agent.start("Two F8 presses test")
            assert agent.status == AgentStatus.RUNNING

            # Press 1: down + up -> PAUSED
            assert pc.handle_key_event(_VK_F8, _WM_KEYDOWN, modifier_held=False) is True
            assert pc.handle_key_event(_VK_F8, _WM_KEYUP, modifier_held=False) is True
            time.sleep(0.1)
            assert agent.status == AgentStatus.PAUSED

            # Press 2: down + up -> RUNNING
            assert pc.handle_key_event(_VK_F8, _WM_KEYDOWN, modifier_held=False) is True
            assert pc.handle_key_event(_VK_F8, _WM_KEYUP, modifier_held=False) is True
            time.sleep(0.1)
            assert agent.status == AgentStatus.RUNNING

            assert transitions == ["PAUSED", "RESUMED"]
        finally:
            agent.stop()
            gate.set()
            if agent._thread:
                agent._thread.join(timeout=2.0)
            pc.stop_listener()

    def test_stale_f8_held_recovers_if_keyup_missed(self):
        """If a WM_KEYUP is lost, a new F8 press after the quiet gap still toggles."""
        from unittest.mock import patch
        from safety.controller import _VK_F8, _WM_KEYDOWN

        pc = PauseController(should_capture=lambda: True)
        with patch("safety.controller.time.monotonic", side_effect=[10.0, 10.05, 11.0]):
            # Initial press at t=10.0
            assert pc.handle_key_event(_VK_F8, _WM_KEYDOWN, modifier_held=False) is True
            assert pc._pending_toggles == 1
            # Auto-repeat at t=10.05 (gap 0.05s) -> suppressed, NOT toggled
            assert pc.handle_key_event(_VK_F8, _WM_KEYDOWN, modifier_held=False) is True
            assert pc._pending_toggles == 1
            # New press at t=11.0 (gap 0.95s, missed WM_KEYUP) -> resets and toggles
            assert pc.handle_key_event(_VK_F8, _WM_KEYDOWN, modifier_held=False) is True
            assert pc._pending_toggles == 2