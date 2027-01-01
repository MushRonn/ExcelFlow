"""Tests for vision modules."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from vision.ocr import OCR
from vision.recognition import ImageRecognizer, MatchResult
from vision.screen_analyzer import ScreenAnalyzer, ScreenAnalysis, UIElement, analyze_screen
from vision.element_detector import ElementDetector, ElementLocation


class TestOCR:
    """Tests for OCR engine."""

    def test_ocr_creation(self):
        ocr = OCR()
        assert ocr.lang == "eng"

    def test_extract_text_empty(self):
        ocr = OCR()
        # We can't easily test OCR without an image, but we can test the class
        assert ocr is not None


class TestImageRecognizer:
    """Tests for image recognition."""

    def test_recognizer_creation(self):
        recognizer = ImageRecognizer()
        assert recognizer.threshold == 0.8

    def test_recognizer_custom_threshold(self):
        recognizer = ImageRecognizer(threshold=0.9)
        assert recognizer.threshold == 0.9

    def test_match_result_default(self):
        result = MatchResult(found=False, confidence=0.0)
        assert not result.found
        assert result.confidence == 0.0
        assert result.center is None

    def test_match_result_with_center(self):
        result = MatchResult(found=True, confidence=0.95, center=(100, 200))
        assert result.found
        assert result.confidence == 0.95
        assert result.center == (100, 200)


class TestScreenAnalyzer:
    """Tests for screen analyzer."""

    def test_analyzer_creation(self):
        analyzer = ScreenAnalyzer()
        assert analyzer is not None

    def test_screen_analysis_defaults(self):
        analysis = ScreenAnalysis(image_path="test.png")
        assert analysis.image_path == "test.png"
        assert not analysis.excel_online_detected
        assert not analysis.ribbon_visible
        assert not analysis.formula_bar_visible
        assert not analysis.cell_grid_visible
        assert analysis.selected_cell is None
        assert analysis.worksheets == []
        assert analysis.active_worksheet is None
        assert not analysis.dialog_open
        assert not analysis.context_menu_open
        assert analysis.ui_elements == []
        assert analysis.ocr_text == ""


class TestElementDetector:
    """Tests for element detector."""

    def test_detector_creation(self):
        detector = ElementDetector()
        assert detector is not None

    def test_detector_with_template_dir(self):
        detector = ElementDetector(template_dir="templates")
        assert detector.template_dir == "templates"

    def test_element_location_default(self):
        loc = ElementLocation(name="test", found=False)
        assert loc.name == "test"
        assert not loc.found
        assert loc.center is None
        assert loc.confidence == 0.0


class TestAnalyzeScreenFunction:
    """Tests for the top-level analyze_screen interface."""

    def test_analyze_screen_with_synthetic_image(self, tmp_path):
        from unittest.mock import patch
        from PIL import Image

        img_path = tmp_path / "excel_screen.png"
        Image.new("RGB", (200, 100), color=(255, 255, 255)).save(img_path)

        sample_ocr = "Excel Workbook\nHome Insert Formulas Data\nfx\nA1 B2 Sheet1"
        with patch("vision.ocr.pytesseract.image_to_string", return_value=sample_ocr):
            result = analyze_screen(str(img_path))

        assert isinstance(result, ScreenAnalysis)
        assert result.image_path == str(img_path)
        assert result.excel_online_detected is True
        assert result.ribbon_visible is True
        assert result.formula_bar_visible is True
        assert result.cell_grid_visible is True
        assert result.selected_cell == "A1"