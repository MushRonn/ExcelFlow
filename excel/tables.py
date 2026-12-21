"""Table management for AutoExcel.

Handles creating and formatting Excel tables.
"""

from __future__ import annotations

from automation.input_controller import InputController


class TableManager:
    """Manages Excel tables."""

    def __init__(self) -> None:
        self.controller = InputController()

    def create_table(self, range_ref: str, has_headers: bool = True) -> None:
        """Create a table from a range of cells."""
        self.controller.hotkey("ctrl", "g")
        self.controller.type_text(range_ref)
        self.controller.press_enter()
        # Ctrl+T to create table
        self.controller.hotkey("ctrl", "t")
        if has_headers:
            self.controller.press_enter()  # Confirm "My table has headers"

    def format_table(self, range_ref: str, style: str = "default") -> None:
        """Apply a table style."""
        self.select_range(range_ref)
        self.controller.hotkey("alt", "h")  # Home tab, format as table

    def add_header_row(self, range_ref: str, headers: list[str]) -> None:
        """Add a header row to a table."""
        self.controller.hotkey("ctrl", "g")
        self.controller.type_text(f"{range_ref.split(':')[0]}")
        self.controller.press_enter()
        for header in headers:
            self.controller.type_text(header)
            self.controller.press(tab=True)

    def select_range(self, range_ref: str) -> None:
        """Select a range."""
        self.controller.hotkey("ctrl", "g")
        self.controller.type_text(range_ref)
        self.controller.press_enter()