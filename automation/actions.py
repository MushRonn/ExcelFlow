"""Action executor for AutoExcel.

Executes high-level actions through the automation engine with validation,
retries, and safety checks.
"""

from __future__ import annotations

import time
from typing import Any, Optional

from core.action_types import Action, ActionType
from core.agent import ActionResult
from safety.emergency_stop import EmergencyStopException
from safety.input_gate import input_gate
from safety.focus_guard import focus_guard
from safety.action_validator import action_validator
from automation.input_controller import InputController


class ActionExecutor:
    """Executes automation actions with validation and safety."""

    def __init__(self) -> None:
        self.controller = InputController()
        self._retry_delays = [0.5, 1.0, 2.0]

    def execute(self, action: dict[str, Any]) -> ActionResult:
        """Execute an action dictionary.

        Validates, executes with retries, and returns a result.
        """
        action_type = action.get("type", "")
        target = action.get("target", "")
        value = action.get("value")
        parameters = action.get("parameters", {})
        max_retries = action.get("max_retries", 3)
        timeout = action.get("timeout", 30.0)

        result = ActionResult(
            success=False,
            action=action_type,
            details="",
        )

        last_error = ""
        for attempt in range(max_retries + 1):
            try:
                # Check safety before each attempt
                input_gate.check_and_raise()

                # Verify strict Excel focus for all input actions
                if action_type in (
                    "click_cell",
                    "select_range",
                    "enter_text",
                    "enter_number",
                    "enter_formula",
                    "press_key",
                    "hotkey",
                    "scroll",
                ):
                    if not focus_guard.is_excel_focused():
                        raise RuntimeError("Excel window is not focused")

                # Execute based on type
                if action_type == "click_cell":
                    self._click_cell(target, parameters)
                elif action_type == "select_range":
                    self._select_range(target, parameters)
                elif action_type == "enter_text":
                    self._enter_text(target, str(value), parameters)
                elif action_type == "enter_number":
                    self._enter_number(target, value, parameters)
                elif action_type == "enter_formula":
                    self._enter_formula(target, str(value), parameters)
                elif action_type == "press_key":
                    self._press_key(str(value), parameters)
                elif action_type == "hotkey":
                    self._hotkey(parameters)
                elif action_type == "wait":
                    self._wait(parameters)
                elif action_type == "scroll":
                    self._scroll(parameters)
                elif action_type == "screenshot":
                    self._screenshot(parameters)
                else:
                    raise ValueError(f"Unknown action type: {action_type}")

                result.success = True
                result.details = f"Action {action_type} completed successfully"
                result.retry_count = attempt
                return result

            except EmergencyStopException as exc:
                result.error = str(exc)
                result.retry_count = attempt
                return result

            except Exception as exc:  # noqa: BLE001
                last_error = str(exc)
                result.error = last_error
                result.retry_count = attempt

                if attempt < max_retries:
                    delay = self._retry_delays[min(attempt, len(self._retry_delays) - 1)]
                    time.sleep(delay)

        result.success = False
        result.details = f"Action {action_type} failed after {max_retries + 1} attempts: {last_error}"
        return result

    def _click_cell(self, target: str, parameters: dict[str, Any]) -> None:
        """Click a cell by coordinate or cell reference."""
        x = parameters.get("x")
        y = parameters.get("y")
        if x is not None and y is not None:
            self.controller.click(x, y)
        else:
            raise ValueError(f"Cannot click cell '{target}': no coordinates provided")

    def _select_range(self, target: str, parameters: dict[str, Any]) -> None:
        """Select a range by dragging."""
        x1 = parameters.get("x1")
        y1 = parameters.get("y1")
        x2 = parameters.get("x2")
        y2 = parameters.get("y2")
        if all(v is not None for v in (x1, y1, x2, y2)):
            self.controller.select_range(x1, y1, x2, y2)
        else:
            raise ValueError(f"Cannot select range '{target}': missing coordinates")

    def _enter_text(self, target: str, text: str, parameters: dict[str, Any]) -> None:
        """Enter text at the current or specified location."""
        if parameters.get("click_first"):
            x = parameters.get("x")
            y = parameters.get("y")
            if x is not None and y is not None:
                self.controller.click(x, y)
        self.controller.type_text(text)
        if parameters.get("press_enter", True):
            self.controller.press_enter()

    def _enter_number(self, target: str, number: Any, parameters: dict[str, Any]) -> None:
        """Enter a number."""
        self._enter_text(target, str(number), parameters)

    def _enter_formula(self, target: str, formula: str, parameters: dict[str, Any]) -> None:
        """Enter an Excel formula."""
        if parameters.get("click_first"):
            x = parameters.get("x")
            y = parameters.get("y")
            if x is not None and y is not None:
                self.controller.click(x, y)
        self.controller.type_text(formula)
        if parameters.get("press_enter", True):
            self.controller.press_enter()

    def _press_key(self, key: str, parameters: dict[str, Any]) -> None:
        """Press a key."""
        presses = parameters.get("presses", 1)
        self.controller.keyboard.press(key, presses=presses)

    def _hotkey(self, parameters: dict[str, Any]) -> None:
        """Press a key combination."""
        keys = parameters.get("keys", [])
        if isinstance(keys, list):
            self.controller.hotkey(*keys)
        else:
            raise ValueError("hotkey requires 'keys' as a list")

    def _wait(self, parameters: dict[str, Any]) -> None:
        """Wait for a specified duration."""
        seconds = parameters.get("seconds", 1.0)
        self.controller.keyboard.pause(seconds)

    def _scroll(self, parameters: dict[str, Any]) -> None:
        """Scroll the mouse wheel."""
        clicks = parameters.get("clicks", 3)
        self.controller.scroll(clicks)

    def _screenshot(self, parameters: dict[str, Any]) -> None:
        """Capture a screenshot."""
        from vision.screenshot import capture_screen
        capture_screen()