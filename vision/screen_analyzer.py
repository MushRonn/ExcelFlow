"""Screen analyzer for AutoExcel.

Analyzes screenshots to understand the current UI state,
detecting Excel Online interface elements.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import cv2
import numpy as np

from vision.screenshot import load_image
from vision.ocr import OCR
from vision.recognition import ImageRecognizer, MatchResult


@dataclass
class UIElement:
    """A detected UI element."""
    type: str  # button, cell, ribbon, menu, tab, etc.
    text: str
    center: tuple[int, int]
    confidence: float
    bounding_box: Optional[tuple[int, int, int, int]] = None


@dataclass
class ScreenAnalysis:
    """Complete analysis of a screen capture."""
    image_path: str
    excel_online_detected: bool = False
    ribbon_visible: bool = False
    formula_bar_visible: bool = False
    cell_grid_visible: bool = False
    selected_cell: Optional[str] = None
    worksheets: list[str] = field(default_factory=list)
    active_worksheet: Optional[str] = None
    dialog_open: bool = False
    context_menu_open: bool = False
    ui_elements: list[UIElement] = field(default_factory=list)
    ocr_text: str = ""


class ScreenAnalyzer:
    """Analyzes screenshots to understand the current UI state."""

    def __init__(self) -> None:
        self.ocr = OCR()
        self.recognizer = ImageRecognizer()

    def analyze(self, image_path: str) -> ScreenAnalysis:
        """Analyze a screenshot and return UI state."""
        image = load_image(image_path)
        ocr_text = self.ocr.extract_text(image)

        analysis = ScreenAnalysis(image_path=image_path, ocr_text=ocr_text)

        # Detect Excel Online presence
        analysis.excel_online_detected = self._detect_excel_online(ocr_text)

        # Detect ribbon
        analysis.ribbon_visible = self._detect_ribbon(ocr_text)

        # Detect formula bar
        analysis.formula_bar_visible = self._detect_formula_bar(ocr_text)

        # Detect cell grid
        analysis.cell_grid_visible = self._detect_cell_grid(ocr_text)

        # Detect worksheets
        analysis.worksheets = self._detect_worksheets(ocr_text)

        # Detect selected cell from formula bar or name box
        analysis.selected_cell = self._detect_selected_cell(ocr_text)

        # Detect dialogs
        analysis.dialog_open = self._detect_dialog(ocr_text)

        # Extract UI elements
        analysis.ui_elements = self._extract_ui_elements(ocr_text)

        return analysis

    def _detect_excel_online(self, ocr_text: str) -> bool:
        """Check if Excel Online is detected in the OCR text."""
        indicators = ["excel", "workbook", "worksheet", "formula", "ribbon"]
        text_lower = ocr_text.lower()
        return any(indicator in text_lower for indicator in indicators)

    def _detect_ribbon(self, ocr_text: str) -> bool:
        """Check if the Excel ribbon is visible."""
        ribbon_indicators = ["home", "insert", "page layout", "formulas", "data", "review", "view"]
        text_lower = ocr_text.lower()
        return any(indicator in text_lower for indicator in ribbon_indicators)

    def _detect_formula_bar(self, ocr_text: str) -> bool:
        """Check if the formula bar is visible."""
        return "formula" in ocr_text.lower() or "fx" in ocr_text.lower()

    def _detect_cell_grid(self, ocr_text: str) -> bool:
        """Check if the cell grid is visible."""
        # Cell references like A1, B2, etc.
        import re
        cell_pattern = re.findall(r'\b[A-Z]{1,3}\d{1,4}\b', ocr_text)
        return len(cell_pattern) > 0

    def _detect_worksheets(self, ocr_text: str) -> list[str]:
        """Detect worksheet tab names."""
        # This is heuristic - worksheet tabs appear at the bottom
        import re
        # Common sheet names or patterns
        lines = ocr_text.split("\n")
        sheets = []
        for line in lines:
            line = line.strip()
            if line and len(line) < 30 and not any(
                x in line.lower() for x in ["home", "insert", "formula", "data", "review", "view"]
            ):
                sheets.append(line)
        return sheets[:10]  # Limit results

    def _detect_selected_cell(self, ocr_text: str) -> Optional[str]:
        """Detect the currently selected cell from Name Box or formula bar."""
        import re
        # Look for cell reference patterns like A1, B2, etc.
        cell_pattern = re.findall(r'\b[A-Z]{1,3}\d{1,4}\b', ocr_text)
        if cell_pattern:
            return cell_pattern[0]
        return None

    def _detect_dialog(self, ocr_text: str) -> bool:
        """Check if a dialog box is open."""
        dialog_indicators = ["dialog", "popup", "confirm", "cancel", "ok", "save"]
        text_lower = ocr_text.lower()
        return any(indicator in text_lower for indicator in dialog_indicators)

    def _extract_ui_elements(self, ocr_text: str) -> list[UIElement]:
        """Extract UI elements from OCR text."""
        elements = []
        lines = ocr_text.split("\n")
        y = 0
        for line in lines:
            line = line.strip()
            if line:
                elements.append(UIElement(
                    type="text",
                    text=line,
                    center=(0, y),
                    confidence=0.0,
                ))
                y += 20
        return elements

    def compare_with_expected(
        self,
        before_path: str,
        after_path: str,
    ) -> float:
        """Compare two screenshots and return similarity score."""
        return self.recognizer.compare_images(before_path, after_path)


def analyze_screen(image_path: str) -> ScreenAnalysis:
    """Analyze a screenshot and return UI state."""
    analyzer = ScreenAnalyzer()
    return analyzer.analyze(image_path)