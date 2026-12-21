"""Memory system for AutoExcel.

Tracks execution history, variables, and context for the AI brain.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ActionRecord:
    """Record of an executed action."""
    action: dict[str, Any]
    result: dict[str, Any]
    timestamp: float = field(default_factory=__import__("time").time)


class Memory:
    """Short-term memory for the AI agent."""

    def __init__(self) -> None:
        self._actions: list[ActionRecord] = []
        self._variables: dict[str, Any] = {}
        self._task_context: dict[str, Any] = {}

    def record_action(self, action: dict[str, Any], result: dict[str, Any]) -> None:
        """Record an action and its result."""
        self._actions.append(ActionRecord(action=action, result=result))

    def get_recent_actions(self, limit: int = 10) -> list[ActionRecord]:
        """Get the most recent actions."""
        return self._actions[-limit:]

    def get_context(self) -> dict[str, Any]:
        """Get the current context for the AI."""
        recent = self.get_recent_actions(5)
        return {
            "recent_actions": [
                {"action": r.action, "result": r.result} for r in recent
            ],
            "variables": self._variables,
            "task_context": self._task_context,
        }

    def set_variable(self, key: str, value: Any) -> None:
        """Set a context variable."""
        self._variables[key] = value

    def get_variable(self, key: str, default: Any = None) -> Any:
        """Get a context variable."""
        return self._variables.get(key, default)

    def set_task_context(self, key: str, value: Any) -> None:
        """Set task context."""
        self._task_context[key] = value

    def clear(self) -> None:
        """Clear all memory."""
        self._actions.clear()
        self._variables.clear()
        self._task_context.clear()