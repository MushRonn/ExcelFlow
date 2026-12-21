"""Cell operations for AutoExcel.

Handles selecting cells, entering data, editing cells, copy/paste.
"""

from __future__ import annotations

from automation.input_controller import InputController


class CellManager:
    """Manages cell operations in Excel Online."""

    def __init__(self) -> None:
        self.controller = InputController()

    def select_cell(self, cell_ref: str) -> None:
        """Select a single cell by reference (e.g., "A1")."""
        self.controller.hotkey("ctrl", "g")
        self.controller.type_text(cell_ref)
        self.controller.press_enter()

    def select_range(self, range_ref: str) -> None:
        """Select a range of cells (e.g., "A1:C10")."""
        self.controller.hotkey("ctrl", "g")
        self.controller.type_text(range_ref)
        self.controller.press_enter()

    def enter_text(self, cell_ref: str, text: str) -> None:
        """Enter text into a cell."""
        self.select_cell(cell_ref)
        self.controller.type_text(text)
        self.controller.press_enter()

    def enter_number(self, cell_ref: str, number: float) -> None:
        """Enter a number into a cell."""
        self.select_cell(cell_ref)
        self.controller.type_text(str(number))
        self.controller.press_enter()

    def enter_formula(self, cell_ref: str, formula: str) -> None:
        """Enter an Excel formula into a cell."""
        self.select_cell(cell_ref)
        self.controller.type_text(formula)
        self.controller.press_enter()

    def edit_cell(self, cell_ref: str) -> None:
        """Enter edit mode for a cell."""
        self.select_cell(cell_ref)
        self.controller.hotkey("f2")

    def clear_cell(self, cell_ref: str) -> None:
        """Clear the contents of a cell."""
        self.select_cell(cell_ref)
        self.controller.press_delete()

    def copy_cell(self, cell_ref: str) -> None:
        """Copy a cell's contents."""
        self.select_cell(cell_ref)
        self.controller.hotkey("ctrl", "c")

    def paste_cell(self, cell_ref: str) -> None:
        """Paste into a cell."""
        self.select_cell(cell_ref)
        self.controller.hotkey("ctrl", "v")

    def copy_range(self, range_ref: str) -> None:
        """Copy a range of cells."""
        self.select_range(range_ref)
        self.controller.hotkey("ctrl", "c")

    def paste_range(self, range_ref: str) -> None:
        """Paste into a range of cells."""
        self.select_range(range_ref)
        self.controller.hotkey("ctrl", "v")