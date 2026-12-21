"""Excel navigation for AutoExcel.

Handles navigation within Excel Online: opening workbooks, switching
worksheets, moving between cells, etc.
"""

from __future__ import annotations

from typing import Optional

from automation.input_controller import InputController
from safety.focus_guard import focus_guard


class ExcelNavigator:
    """Navigates within Excel Online using mouse and keyboard."""

    def __init__(self) -> None:
        self.controller = InputController()

    def open_excel_online(self) -> None:
        """Navigate to Excel Online in Chrome."""
        from automation.browser import ChromeManager

        chrome = ChromeManager()
        chrome.launch()

    def create_new_workbook(self) -> None:
        """Create a new blank workbook in Excel Online."""
        # Click "New blank workbook" or use keyboard shortcut
        self.controller.hotkey("ctrl", "n")

    def switch_to_worksheet(self, sheet_name: str) -> None:
        """Switch to a worksheet by name."""
        # Click on the worksheet tab at the bottom
        focus_guard.wait_for_focus(require_chrome=True, timeout=5.0)
        self.controller.press_escape()  # Exit any editing mode

    def create_worksheet(self, name: str) -> None:
        """Create a new worksheet with the given name."""
        # Click the "+" button next to worksheet tabs
        self.controller.hotkey("alt", "h")  # Home tab
        self.controller.press("r")  # Format (may vary)
        # Rename the new sheet
        self.right_click_tab(name)

    def right_click_tab(self, name: str) -> None:
        """Right-click a worksheet tab to rename it."""
        pass  # Coordinates determined by visual detection

    def select_cell(self, cell_ref: str) -> None:
        """Select a cell by its reference (e.g., "A1", "B2")."""
        # Click the Name Box, type the cell reference, press Enter
        self.controller.hotkey("ctrl", "g")  # Go To dialog
        self.controller.type_text(cell_ref)
        self.controller.press_enter()

    def select_range(self, range_ref: str) -> None:
        """Select a range of cells (e.g., "A1:C10")."""
        self.controller.hotkey("ctrl", "g")
        self.controller.type_text(range_ref)
        self.controller.press_enter()

    def navigate_to_cell(self, column: str, row: int) -> None:
        """Navigate to a specific cell using arrow keys from current position."""
        # This is relative navigation - used when we know current position
        pass

    def go_to_name_box(self) -> None:
        """Focus the Name Box."""
        # Alt + F3 or click Name Box
        self.controller.hotkey("ctrl", "g")

    def click_formula_bar(self) -> None:
        """Click the formula bar to enter a formula."""
        pass  # Coordinates determined by visual detection

    def exit_edit_mode(self) -> None:
        """Exit cell editing mode."""
        self.controller.press_escape()