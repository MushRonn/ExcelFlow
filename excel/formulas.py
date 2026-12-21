"""Formula engine for AutoExcel.

Generates and enters Excel formulas with proper cell references.
"""

from __future__ import annotations

from typing import Optional

from automation.input_controller import InputController


class FormulaEngine:
    """Manages formula entry in Excel Online."""

    def __init__(self) -> None:
        self.controller = InputController()

    # Common formula templates
    FORMULAS = {
        "SUM": "=SUM({range})",
        "AVERAGE": "=AVERAGE({range})",
        "COUNT": "=COUNT({range})",
        "COUNTA": "=COUNTA({range})",
        "MAX": "=MAX({range})",
        "MIN": "=MIN({range})",
        "IF": "=IF({condition}, {true_value}, {false_value})",
        "IFS": "=IFS({condition1}, {value1}, [condition2], [value2], ...)",
        "SUMIF": "=SUMIF({range}, {criteria}, {sum_range})",
        "SUMIFS": "=SUMIFS({sum_range}, {criteria_range1}, {criteria1})",
        "COUNTIF": "=COUNTIF({range}, {criteria})",
        "COUNTIFS": "=COUNTIFS({criteria_range1}, {criteria1})",
        "VLOOKUP": "=VLOOKUP({lookup_value}, {table_array}, {col_index}, [range_lookup])",
        "XLOOKUP": "=XLOOKUP({lookup_value}, {lookup_array}, {return_array})",
        "INDEX": "=INDEX({array}, {row_num}, [column_num])",
        "MATCH": "=MATCH({lookup_value}, {lookup_array}, [match_type])",
        "IFERROR": "=IFERROR({value}, {value_if_error})",
        "ROUND": "=ROUND({number}, {num_digits})",
        "TODAY": "=TODAY()",
        "NOW": "=NOW()",
        "TEXT": "=TEXT({value}, {format_text})",
        "CONCAT": "=CONCAT({text1}, {text2})",
        "LEFT": "=LEFT({text}, {num_chars})",
        "RIGHT": "=RIGHT({text}, {num_chars})",
        "MID": "=MID({text}, {start_num}, {num_chars})",
    }

    def build_formula(self, name: str, **kwargs: str) -> str:
        """Build a formula from a template."""
        if name not in self.FORMULAS:
            raise ValueError(f"Unknown formula: {name}")
        template = self.FORMULAS[name]
        return template.format(**kwargs)

    def enter_formula(self, cell_ref: str, formula: str) -> None:
        """Enter a formula into a cell."""
        if not formula.startswith("="):
            formula = "=" + formula
        self.controller.hotkey("ctrl", "g")
        self.controller.type_text(cell_ref)
        self.controller.press_enter()
        self.controller.type_text(formula)
        self.controller.press_enter()

    def enter_relative_formula(self, cell_ref: str, formula: str) -> None:
        """Enter a formula using relative references."""
        self.enter_formula(cell_ref, formula)

    def enter_absolute_formula(self, cell_ref: str, formula: str) -> None:
        """Enter a formula using absolute references ($ signs)."""
        self.enter_formula(cell_ref, formula)

    def enter_cross_sheet_formula(self, cell_ref: str, sheet: str, formula: str) -> None:
        """Enter a formula referencing another worksheet."""
        # Cross-sheet reference: =Sheet1!A1
        self.enter_formula(cell_ref, formula)

    def sum_range(self, cell_ref: str, range_ref: str) -> None:
        """Enter a SUM formula."""
        formula = self.build_formula("SUM", range=range_ref)
        self.enter_formula(cell_ref, formula)

    def average_range(self, cell_ref: str, range_ref: str) -> None:
        """Enter an AVERAGE formula."""
        formula = self.build_formula("AVERAGE", range=range_ref)
        self.enter_formula(cell_ref, formula)

    def count_range(self, cell_ref: str, range_ref: str) -> None:
        """Enter a COUNT formula."""
        formula = self.build_formula("COUNT", range=range_ref)
        self.enter_formula(cell_ref, formula)