"""Dashboard builder for AutoExcel.

Creates professional dashboards with KPIs, charts, and tables.
"""

from __future__ import annotations

from automation.input_controller import InputController


class DashboardBuilder:
    """Builds professional dashboards in Excel Online."""

    def __init__(self) -> None:
        self.controller = InputController()
        self.navigation = __import__("excel.navigation", fromlist=["ExcelNavigator"]).ExcelNavigator()

    def create_dashboard(
        self,
        title: str,
        kpis: list[dict],
        charts: list[dict],
        tables: list[dict],
    ) -> None:
        """Create a complete dashboard."""
        # Create a dashboard worksheet
        self.navigation.create_worksheet("Dashboard")

        # Add title
        self.navigation.select_cell("A1")
        self.controller.type_text(title)
        self.controller.press_enter()

        # Add KPIs
        row = 3
        for kpi in kpis:
            self.navigation.select_cell(f"A{row}")
            self.controller.type_text(kpi.get("name", "KPI"))
            self.navigation.select_cell(f"B{row}")
            self.controller.type_text(str(kpi.get("value", 0)))
            row += 1

        # Add charts
        # Add tables

    def add_kpi_card(
        self,
        cell_ref: str,
        label: str,
        value: str,
        format_type: str = "number",
    ) -> None:
        """Add a KPI card to the dashboard."""
        self.navigation.select_cell(cell_ref)
        self.controller.type_text(label)
        # Format as KPI