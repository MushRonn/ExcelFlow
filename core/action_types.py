"""Action type definitions for AutoExcel."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class ActionType(Enum):
    # Navigation
    OPEN_CHROME = "open_chrome"
    NAVIGATE_EXCEL_ONLINE = "navigate_excel_online"
    CLICK_RIBBON_BUTTON = "click_ribbon_button"
    CLICK_CELL = "click_cell"
    SELECT_RANGE = "select_range"

    # Workbook
    CREATE_WORKBOOK = "create_workbook"
    RENAME_WORKBOOK = "rename_workbook"
    CREATE_WORKSHEET = "create_worksheet"
    RENAME_WORKSHEET = "rename_worksheet"
    DELETE_WORKSHEET = "delete_worksheet"
    SWITCH_WORKSHEET = "switch_worksheet"

    # Cell operations
    ENTER_TEXT = "enter_text"
    ENTER_NUMBER = "enter_number"
    ENTER_FORMULA = "enter_formula"
    EDIT_CELL = "edit_cell"
    CLEAR_CELL = "clear_cell"
    COPY_PASTE = "copy_paste"

    # Formatting
    SET_FONT = "set_font"
    SET_FONT_SIZE = "set_font_size"
    SET_FONT_COLOR = "set_font_color"
    SET_BACKGROUND_COLOR = "set_background_color"
    SET_BOLD = "set_bold"
    SET_ITALIC = "set_italic"
    SET_UNDERLINE = "set_underline"
    SET_BORDERS = "set_borders"
    SET_ALIGNMENT = "set_alignment"
    SET_NUMBER_FORMAT = "set_number_format"
    SET_COLUMN_WIDTH = "set_column_width"
    SET_ROW_HEIGHT = "set_row_height"
    MERGE_CELLS = "merge_cells"
    WRAP_TEXT = "wrap_text"

    # Tables
    CREATE_TABLE = "create_table"
    FORMAT_TABLE = "format_table"

    # Charts
    CREATE_CHART = "create_chart"

    # Conditional formatting
    APPLY_CONDITIONAL_FORMATTING = "apply_conditional_formatting"

    # System
    WAIT = "wait"
    SCROLL = "scroll"
    PRESS_KEY = "press_key"
    HOTKEY = "hotkey"
    SCREENSHOT = "screenshot"

    # Safety
    APPROVAL_REQUEST = "approval_request"
    EMERGENCY_STOP = "emergency_stop"
    PAUSE = "pause"
    RESUME = "resume"


@dataclass
class Action:
    """Represents a single automation action."""
    type: ActionType
    target: str = ""
    value: Any = None
    parameters: dict[str, Any] = field(default_factory=dict)
    timeout: float = 30.0
    retry_count: int = 0
    max_retries: int = 3
    requires_approval: bool = False
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type.value,
            "target": self.target,
            "value": self.value,
            "parameters": self.parameters,
            "timeout": self.timeout,
            "retry_count": self.retry_count,
            "max_retries": self.max_retries,
            "requires_approval": self.requires_approval,
            "description": self.description,
        }