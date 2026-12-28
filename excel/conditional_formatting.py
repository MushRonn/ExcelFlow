"""Conditional formatting for AutoExcel.

Handles applying conditional formatting rules to cells.
"""

from __future__ import annotations

from typing import Optional

from automation.input_controller import InputController


class ConditionalFormattingManager:
    """Manages conditional formatting in Excel Online."""

    def __init__(self) -> None:
        self.controller = InputController()

    def apply_rule(
        self,
        range_ref: str,
        rule_type: str,
        formula: Optional[str] = None,
        format_options: Optional[dict] = None,
    ) -> None:
        """Apply a conditional formatting rule."""
        self.select_range(range_ref)
        self.controller.hotkey("alt", "h")  # Home tab, conditional formatting

    def highlight_cells(
        self,
        range_ref: str,
        condition: str,
        value: str,
        color: str = "yellow",
    ) -> None:
        """Highlight cells based on a condition."""
        self.select_range(range_ref)
        self.controller.hotkey("alt", "h")

    def data_bars(self, range_ref: str) -> None:
        """Add data bars to a range."""
        self.select_range(range_ref)
        self.controller.hotkey("alt", "h")

    def color_scale(self, range_ref: str) -> None:
        """Add a color scale to a range."""
        self.select_range(range_ref)
        self.controller.hotkey("alt", "h")

    def icon_set(self, range_ref: str) -> None:
        """Add an icon set to a range."""
        self.select_range(range_ref)
        self.controller.hotkey("alt", "h")

    def clear_rules(self, range_ref: str) -> None:
        """Clear conditional formatting from a range."""
        self.select_range(range_ref)
        self.controller.hotkey("alt", "h")

    def select_range(self, range_ref: str) -> None:
        """Select a range."""
        self.controller.hotkey("ctrl", "g")
        self.controller.type_text(range_ref)
        self.controller.press_enter()