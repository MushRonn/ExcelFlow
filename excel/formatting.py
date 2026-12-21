"""Formatting for AutoExcel.

Handles font, color, borders, alignment, and number formatting.
"""

from __future__ import annotations

from automation.input_controller import InputController


class FormattingManager:
    """Manages formatting operations in Excel Online."""

    def __init__(self) -> None:
        self.controller = InputController()

    def set_font(self, cell_ref: str, font_name: str) -> None:
        """Set the font family for a cell or range."""
        self.controller.hotkey("ctrl", "g")
        self.controller.type_text(cell_ref)
        self.controller.press_enter()
        # Open font dropdown - Alt+H, then FF (approx)
        self.controller.hotkey("alt", "h")
        self.controller.type_text(font_name)
        self.controller.press_enter()

    def set_font_size(self, cell_ref: str, size: int) -> None:
        """Set the font size."""
        self.controller.hotkey("ctrl", "g")
        self.controller.type_text(cell_ref)
        self.controller.press_enter()
        self.controller.hotkey("alt", "h", "f", "s")
        self.controller.type_text(str(size))
        self.controller.press_enter()

    def set_font_color(self, cell_ref: str, color: str) -> None:
        """Set the font color."""
        self.select_cell(cell_ref)
        self.controller.hotkey("alt", "h")  # Home tab

    def set_background_color(self, cell_ref: str, color: str) -> None:
        """Set the background/fill color."""
        self.select_cell(cell_ref)
        self.controller.hotkey("alt", "h")

    def set_bold(self, cell_ref: str) -> None:
        """Apply bold formatting."""
        self.select_cell(cell_ref)
        self.controller.hotkey("ctrl", "b")

    def set_italic(self, cell_ref: str) -> None:
        """Apply italic formatting."""
        self.select_cell(cell_ref)
        self.controller.hotkey("ctrl", "i")

    def set_underline(self, cell_ref: str) -> None:
        """Apply underline formatting."""
        self.select_cell(cell_ref)
        self.controller.hotkey("ctrl", "u")

    def set_borders(self, cell_ref: str, border_style: str = "all") -> None:
        """Apply borders to a cell or range."""
        self.select_cell(cell_ref)
        self.controller.hotkey("alt", "h")  # Home tab, then borders

    def set_alignment(self, cell_ref: str, alignment: str = "center") -> None:
        """Set text alignment (left, center, right, justify)."""
        self.select_cell(cell_ref)
        alignment_keys = {
            "left": "alt",
            "center": "alt",
            "right": "alt",
        }

    def set_number_format(self, cell_ref: str, format_type: str) -> None:
        """Set number format (General, Number, Currency, Percentage, Date, etc.)."""
        self.select_cell(cell_ref)
        self.controller.hotkey("alt", "h")  # Home tab, then number format

    def set_currency_format(self, cell_ref: str) -> None:
        """Apply currency format."""
        self.set_number_format(cell_ref, "Currency")

    def set_percentage_format(self, cell_ref: str) -> None:
        """Apply percentage format."""
        self.set_number_format(cell_ref, "Percentage")

    def set_date_format(self, cell_ref: str) -> None:
        """Apply date format."""
        self.set_number_format(cell_ref, "Date")

    def set_column_width(self, column: str, width: float) -> None:
        """Set column width."""
        self.controller.hotkey("ctrl", "g")
        self.controller.type_text(f"{column}1")
        self.controller.press_enter()
        self.controller.hotkey("alt", "h", "o", "w")
        self.controller.type_text(str(width))
        self.controller.press_enter()

    def set_row_height(self, row: int, height: float) -> None:
        """Set row height."""
        self.controller.hotkey("ctrl", "g")
        self.controller.type_text(f"A{row}")
        self.controller.press_enter()
        self.controller.hotkey("alt", "h", "o", "h")
        self.controller.type_text(str(height))
        self.controller.press_enter()

    def merge_cells(self, range_ref: str) -> None:
        """Merge a range of cells."""
        self.select_range(range_ref)
        self.controller.hotkey("alt", "h")  # Home tab, merge cells

    def wrap_text(self, cell_ref: str) -> None:
        """Enable text wrapping."""
        self.select_cell(cell_ref)
        self.controller.hotkey("alt", "h")  # Home tab, wrap text

    def select_cell(self, cell_ref: str) -> None:
        """Select a cell."""
        self.controller.hotkey("ctrl", "g")
        self.controller.type_text(cell_ref)
        self.controller.press_enter()

    def select_range(self, range_ref: str) -> None:
        """Select a range."""
        self.controller.hotkey("ctrl", "g")
        self.controller.type_text(range_ref)
        self.controller.press_enter()