"""Error recovery for AutoExcel.

Handles recovery from failed actions and unexpected states.
"""

from __future__ import annotations

from typing import Optional

from automation.input_controller import InputController


class RecoveryManager:
    """Manages recovery from errors during automation."""

    def __init__(self) -> None:
        self.controller = InputController()
        self._recovery_strategies = {
            "dialog_open": self._dismiss_dialog,
            "wrong_cell": self._reselect_cell,
            "formula_error": self._fix_formula,
            "lost_focus": self._regain_focus,
        }

    def recover(self, error_type: str, context: dict) -> bool:
        """Attempt to recover from an error."""
        strategy = self._recovery_strategies.get(error_type)
        if strategy:
            return strategy(context)
        return False

    def _dismiss_dialog(self, context: dict) -> bool:
        """Dismiss an open dialog by pressing Escape."""
        self.controller.press_escape()
        return True

    def _reselect_cell(self, context: dict) -> bool:
        """Reselect the intended cell."""
        cell_ref = context.get("cell_ref", "A1")
        self.controller.hotkey("ctrl", "g")
        self.controller.type_text(cell_ref)
        self.controller.press_enter()
        return True

    def _fix_formula(self, context: dict) -> bool:
        """Fix a formula error."""
        self.controller.press_escape()
        formula = context.get("formula", "")
        cell_ref = context.get("cell_ref", "A1")
        self.controller.hotkey("ctrl", "g")
        self.controller.type_text(cell_ref)
        self.controller.press_enter()
        self.controller.type_text(formula)
        self.controller.press_enter()
        return True

    def _regain_focus(self, context: dict) -> bool:
        """Regain focus on Chrome/Excel Online."""
        self.controller.hotkey("alt", "tab")
        return True

    def undo_last_action(self) -> None:
        """Undo the last action."""
        self.controller.hotkey("ctrl", "z")

    def retry_action(self, action: dict, max_retries: int = 3) -> bool:
        """Retry a failed action."""
        for attempt in range(max_retries):
            # Recover state first
            self.recover("lost_focus", {})
            # The actual retry would be handled by the caller
            return True
        return False