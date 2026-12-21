"""Action validator for AutoExcel.

Validates that actions are safe and well-formed before execution.
"""

from __future__ import annotations

from typing import Any

from core.action_types import Action, ActionType


class ActionValidator:
    """Validates actions before they are executed."""

    def __init__(self) -> None:
        self._blocked_patterns: list[str] = []

    def validate(self, action: Action) -> tuple[bool, str]:
        """Validate an action.

        Returns (is_valid, error_message).
        """
        if not action.type:
            return False, "Action has no type"

        if action.timeout <= 0:
            return False, "Action timeout must be positive"

        if action.max_retries < 0:
            return False, "Action max_retries cannot be negative"

        # Validate type-specific requirements
        if action.type in (ActionType.ENTER_TEXT, ActionType.ENTER_NUMBER, ActionType.ENTER_FORMULA):
            if not action.target and not action.value:
                return False, f"Action {action.type.value} requires a target or value"

        if action.type == ActionType.CLICK_CELL:
            if not action.target:
                return False, "CLICK_CELL requires a target cell reference"

        if action.type == ActionType.SELECT_RANGE:
            if not action.target:
                return False, "SELECT_RANGE requires a target range reference"

        # Check blocked patterns
        description_lower = action.description.lower()
        for pattern in self._blocked_patterns:
            if pattern in description_lower:
                return False, f"Action matches blocked pattern: {pattern}"

        return True, ""

    def add_blocked_pattern(self, pattern: str) -> None:
        """Add a pattern that will cause actions to be rejected."""
        self._blocked_patterns.append(pattern)

    def validate_destructive(self, action: Action, approval_result) -> tuple[bool, str]:
        """Validate a destructive action including approval status.

        Returns (is_valid, error_message).
        """
        is_valid, error = self.validate(action)
        if not is_valid:
            return False, error

        from safety.approvals import ApprovalResult

        if approval_result != ApprovalResult.APPROVED:
            return False, "Action requires user approval"

        return True, ""


# Global validator instance
action_validator = ActionValidator()