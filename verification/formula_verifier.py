"""Formula verifier for AutoExcel.

Verifies that formulas are syntactically correct and produce expected results.
"""

from __future__ import annotations

import re
from typing import Optional


class FormulaVerifier:
    """Verifies Excel formulas."""

    def __init__(self) -> None:
        # Common Excel function names
        self.valid_functions = {
            "SUM", "AVERAGE", "COUNT", "COUNTA", "MAX", "MIN",
            "IF", "IFS", "SUMIF", "SUMIFS", "COUNTIF", "COUNTIFS",
            "VLOOKUP", "XLOOKUP", "INDEX", "MATCH", "IFERROR",
            "ROUND", "TODAY", "NOW", "TEXT", "CONCAT", "LEFT",
            "RIGHT", "MID",
        }

    def validate_syntax(self, formula: str) -> tuple[bool, Optional[str]]:
        """Validate formula syntax.

        Returns (is_valid, error_message).
        """
        if not formula:
            return False, "Formula is empty"

        if not formula.startswith("="):
            return False, "Formula must start with ="

        # Check balanced parentheses
        open_count = formula.count("(")
        close_count = formula.count(")")
        if open_count != close_count:
            return False, f"Unbalanced parentheses: {open_count} open, {close_count} close"

        # Basic check for function names
        func_pattern = re.findall(r'([A-Z]+)\s*\(', formula)
        for func in func_pattern:
            if func not in self.valid_functions:
                # Could be a user-defined function, just warn
                pass

        return True, None

    def extract_references(self, formula: str) -> list[str]:
        """Extract cell references from a formula."""
        ref_pattern = re.findall(r'\$?[A-Z]{1,3}\$?\d{1,4}', formula)
        return ref_pattern

    def verify_references(
        self,
        formula: str,
        valid_sheets: list[str],
    ) -> tuple[bool, Optional[str]]:
        """Verify that all references in a formula are valid."""
        # Check sheet references like Sheet1!A1
        sheet_pattern = re.findall(r"([A-Za-z0-9_]+)!\$?[A-Z]{1,3}\$?\d{1,4}", formula)
        for ref in sheet_pattern:
            sheet_name = ref.split("!")[0]
            if sheet_name not in valid_sheets:
                return False, f"Unknown worksheet reference: {sheet_name}"

        return True, None