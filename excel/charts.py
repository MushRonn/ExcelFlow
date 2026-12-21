"""Chart creation for AutoExcel.

Handles creating charts in Excel Online.
"""

from __future__ import annotations

from automation.input_controller import InputController


class ChartManager:
    """Manages chart creation in Excel Online."""

    def __init__(self) -> None:
        self.controller = InputController()

    def create_bar_chart(self, data_range: str, chart_location: str) -> None:
        """Create a bar chart."""
        self.select_range(data_range)
        self.controller.hotkey("alt", "n")  # Insert tab
        self.controller.press("c")  # Chart
        self.controller.press_enter()  # Bar chart

    def create_column_chart(self, data_range: str, chart_location: str) -> None:
        """Create a column chart."""
        self.select_range(data_range)
        self.controller.hotkey("alt", "n")

    def create_line_chart(self, data_range: str, chart_location: str) -> None:
        """Create a line chart."""
        self.select_range(data_range)
        self.controller.hotkey("alt", "n")

    def create_pie_chart(self, data_range: str, chart_location: str) -> None:
        """Create a pie chart."""
        self.select_range(data_range)
        self.controller.hotkey("alt", "n")

    def create_doughnut_chart(self, data_range: str, chart_location: str) -> None:
        """Create a doughnut chart."""
        self.select_range(data_range)
        self.controller.hotkey("alt", "n")

    def select_range(self, range_ref: str) -> None:
        """Select a range."""
        self.controller.hotkey("ctrl", "g")
        self.controller.type_text(range_ref)
        self.controller.press_enter()