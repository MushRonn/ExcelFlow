"""Approval system for destructive operations.

Requires user confirmation before executing potentially destructive actions.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Callable, Optional


class ApprovalType(Enum):
    DELETE_WORKSHEET = "delete_worksheet"
    CLEAR_RANGE = "clear_range"
    OVERWRITE_DATA = "overwrite_data"
    DELETE_WORKBOOK = "delete_workbook"
    CLOSE_UNSAVED = "close_unsaved"


@dataclass
class ApprovalRequest:
    """A request for user approval."""
    type: ApprovalType
    target: str
    description: str
    auto_approve: bool = False


class ApprovalResult(Enum):
    APPROVED = "approved"
    DENIED = "denied"
    PENDING = "pending"


class Approvals:
    """Manages approval requests for destructive operations."""

    def __init__(self, callback: Optional[Callable[[ApprovalRequest], ApprovalResult]] = None) -> None:
        self._callback = callback
        self._pending: dict[str, ApprovalRequest] = {}
        self._results: dict[str, ApprovalResult] = {}

    def request_approval(self, request: ApprovalRequest) -> ApprovalResult:
        """Request approval for an operation. Blocks until answered."""
        if request.auto_approve:
            return ApprovalResult.APPROVED

        if self._callback:
            try:
                result = self._callback(request)
                return result
            except Exception:  # noqa: BLE001
                return ApprovalResult.DENIED

        # Default: deny if no callback configured
        return ApprovalResult.DENIED

    def set_callback(self, callback: Callable[[ApprovalRequest], ApprovalResult]) -> None:
        """Set the approval callback (typically connected to the UI)."""
        self._callback = callback

    def requires_approval(self, action_type: str) -> bool:
        """Check if an action type requires approval."""
        destructive_types = {
            "delete_worksheet",
            "clear_range",
            "overwrite_data",
            "delete_workbook",
            "close_unsaved",
        }
        return action_type in destructive_types


# Global approvals instance
approvals = Approvals()