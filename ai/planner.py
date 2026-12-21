"""Task planner for AutoExcel.

Translates natural-language instructions into structured plans.
"""

from __future__ import annotations

from typing import Any


class Planner:
    """Creates and refines plans for Excel tasks."""

    def __init__(self, provider: Any) -> None:
        self.provider = provider

    def create_plan(self, instruction: str, context: dict[str, Any]) -> dict[str, Any]:
        """Create a high-level execution plan."""
        prompt = f"""You are an expert at planning Excel Online automation tasks.

User instruction: {instruction}

Context from previous actions: {context}

Create a detailed plan as JSON with these fields:
- worksheets: list of worksheet names to create
- columns_per_sheet: dict mapping sheet name to list of column names
- formulas: list of formulas to enter with their target cells
- formatting: list of formatting actions
- charts: list of charts to create
- verification_steps: list of things to verify

Return only valid JSON, no markdown fences, no extra text."""

        response = self.provider.complete(prompt)
        return self._parse_plan(response.content)

    def next_action(
        self,
        instruction: str,
        observation: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Determine the next action based on current screen observation."""
        prompt = f"""You are an autonomous Excel Online operator.

User instruction: {instruction}

Current screen observation: {observation}

Previous actions and results: {context}

Determine the next action to take. Return as JSON:
- type: action type (click_cell, enter_text, enter_formula, select_range, press_key, hotkey, wait, screenshot, create_workbook, create_worksheet, etc.)
- target: target cell or element (e.g., "A1", "B2:C10")
- value: value to enter (for text/number/formula actions)
- parameters: additional parameters
- complete: boolean indicating if the task is complete
- description: human-readable description of the action

Return only valid JSON, no markdown fences, no extra text."""

        response = self.provider.complete(prompt)
        return self._parse_action(response.content)

    def _parse_plan(self, content: str) -> dict[str, Any]:
        """Parse a plan from AI response."""
        import json

        try:
            return json.loads(content)
        except (json.JSONDecodeError, ValueError):
            return {
                "worksheets": ["Sheet1"],
                "columns_per_sheet": {},
                "formulas": [],
                "formatting": [],
                "charts": [],
                "verification_steps": [],
            }

    def _parse_action(self, content: str) -> dict[str, Any]:
        """Parse an action from AI response."""
        import json

        try:
            return json.loads(content)
        except (json.JSONDecodeError, ValueError):
            return {
                "type": "wait",
                "parameters": {"seconds": 1.0},
                "complete": False,
                "description": "Waiting",
            }