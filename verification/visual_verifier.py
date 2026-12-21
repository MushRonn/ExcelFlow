"""Visual verifier for AutoExcel.

Compares expected vs actual visual state of the spreadsheet.
"""

from __future__ import annotations

from vision.screen_analyzer import ScreenAnalyzer


class VisualVerifier:
    """Verifies visual state of Excel Online."""

    def __init__(self) -> None:
        self.analyzer = ScreenAnalyzer()

    def verify_workbook_created(self, image_path: str) -> bool:
        """Verify that a workbook was created."""
        analysis = self.analyzer.analyze(image_path)
        return analysis.excel_online_detected

    def verify_cell_content(self, image_path: str, cell_ref: str, expected_text: str) -> bool:
        """Verify that a cell contains expected text."""
        analysis = self.analyzer.analyze(image_path)
        return expected_text.lower() in analysis.ocr_text.lower()

    def verify_worksheet_exists(self, image_path: str, sheet_name: str) -> bool:
        """Verify that a worksheet tab exists."""
        analysis = self.analyzer.analyze(image_path)
        return sheet_name in analysis.worksheets

    def compare_states(self, before_path: str, after_path: str) -> float:
        """Compare two screen states and return similarity (0-1)."""
        return self.analyzer.compare_with_expected(before_path, after_path)

    def verify_formula_entry(self, image_path: str, formula: str) -> bool:
        """Verify that a formula was entered in the formula bar."""
        analysis = self.analyzer.analyze(image_path)
        # Check if formula text appears in OCR
        formula_without_equals = formula.replace("=", "")
        return formula_without_equals.lower() in analysis.ocr_text.lower()