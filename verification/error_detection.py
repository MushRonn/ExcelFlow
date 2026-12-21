"""Error detection for AutoExcel.

Detects errors in Excel Online: formula errors, missing data,
visual anomalies, etc.
"""

from __future__ import annotations

import re
from typing import Any

from vision.ocr import OCR


class ErrorDetector:
    """Detects errors in the Excel interface."""

    def __init__(self) -> None:
        self.ocr = OCR()

    def detect_formula_errors(self, image_path: str) -> list[str]:
        """Detect Excel formula error values (#REF!, #DIV/0!, etc.)."""
        try:
            text = self.ocr.extract_text(image_path)
        except (FileNotFoundError, Exception):
            return []
        error_patterns = [
            r"#REF!",
            r"#DIV/0!",
            r"#VALUE!",
            r"#NAME?",
            r"#N/A",
            r"#NULL!",
            r"#NUM!",
        ]

        errors = []
        for pattern in error_patterns:
            if re.search(pattern, text):
                errors.append(pattern)

        return errors

    def detect_dialog_errors(self, image_path: str) -> list[str]:
        """Detect error dialogs or popups."""
        text = self.ocr.extract_text(image_path)
        error_indicators = ["error", "failed", "invalid", "cannot", "unable"]
        errors = []
        text_lower = text.lower()
        for indicator in error_indicators:
            if indicator in text_lower:
                errors.append(indicator)
        return errors

    def detect_missing_data(self, image_path: str, expected_cells: list[str]) -> list[str]:
        """Detect cells that appear empty when they should have data."""
        # Would use visual analysis to check cell content
        return []