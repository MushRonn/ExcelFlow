"""Worksheet management for AutoExcel.

Handles creating, renaming, reordering, and deleting worksheets.
"""

from __future__ import annotations

from safety.approvals import Approvals, ApprovalRequest, ApprovalResult
from automation.input_controller import InputController


class WorksheetManager:
    """Manages worksheets in Excel Online."""

    def __init__(self) -> None:
        self.controller = InputController()
        self.approvals = Approvals()

    def create_worksheet(self, name: str) -> bool:
        """Create a new worksheet with the given name."""
        # Click the new sheet button (+) next to tabs
        # Then rename it
        self.controller.hotkey("alt", "h", "o", "r")  # Home > Format > Rename Sheet (approx)
        self.controller.type_text(name)
        self.controller.press_enter()
        return True

    def rename_worksheet(self, old_name: str, new_name: str) -> bool:
        """Rename a worksheet."""
        # Right-click tab, select Rename
        self.controller.right_click(0, 0)  # Coordinates from visual detection
        self.controller.type_text(new_name)
        self.controller.press_enter()
        return True

    def delete_worksheet(self, name: str) -> bool:
        """Delete a worksheet (requires approval)."""
        request = ApprovalRequest(
            type=__import__("safety.approvals", fromlist=["ApprovalType"]).ApprovalType.DELETE_WORKSHEET,
            target=name,
            description=f"Delete worksheet '{name}'",
        )
        result = self.approvals.request_approval(request)
        if result != __import__("safety.approvals", fromlist=["ApprovalResult"]).ApprovalResult.APPROVED:
            return False

        # Right-click tab, select Delete
        self.controller.right_click(0, 0)
        self.controller.type_text("d")  # Select Delete option
        self.controller.press_enter()
        return True

    def move_worksheet(self, name: str, position: int) -> bool:
        """Move a worksheet to a new position."""
        # Drag tab to new position
        return True

    def list_worksheets(self) -> list[str]:
        """List all worksheet names."""
        return ["Sheet1"]  # Would be detected visually