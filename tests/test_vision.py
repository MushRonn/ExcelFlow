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


class TestTesseractDiscoveryAndFailures:
    """Tests for Tesseract executable discovery and missing-binary failure handling."""

    def test_find_tesseract_prefers_explicit_path(self, tmp_path):
        from unittest.mock import patch
        from vision.ocr import find_tesseract_cmd

        fake_exe = tmp_path / "tesseract.exe"
        fake_exe.write_text("stub")

        with patch("vision.ocr.shutil.which", return_value=None):
            assert find_tesseract_cmd(str(fake_exe)) == str(fake_exe)

    def test_find_tesseract_uses_path_when_available(self):
        from unittest.mock import patch
        from vision.ocr import find_tesseract_cmd

        with patch("vision.ocr.TESSERACT_CMD", ""), \
             patch("vision.ocr.shutil.which", return_value=r"C:\Custom\tesseract.exe"):
            assert find_tesseract_cmd() == r"C:\Custom\tesseract.exe"

    def test_find_tesseract_falls_back_to_windows_install_dir(self):
        from unittest.mock import patch
        from vision.ocr import find_tesseract_cmd

        def fake_is_file(self):
            return str(self) == r"C:\Program Files\Tesseract-OCR\tesseract.exe"

        with patch("vision.ocr.TESSERACT_CMD", ""), \
             patch("vision.ocr.shutil.which", return_value=None), \
             patch("vision.ocr.Path.is_file", fake_is_file):
            assert find_tesseract_cmd() == r"C:\Program Files\Tesseract-OCR\tesseract.exe"

    def test_find_tesseract_returns_none_when_unavailable(self):
        from unittest.mock import patch
        from vision.ocr import find_tesseract_cmd

        with patch("vision.ocr.TESSERACT_CMD", ""), \
             patch("vision.ocr.shutil.which", return_value=None), \
             patch("vision.ocr.Path.is_file", return_value=False):
            assert find_tesseract_cmd() is None

    def test_ocr_raises_clear_error_when_tesseract_missing(self):
        from unittest.mock import patch
        import pytesseract
        from PIL import Image

        with patch("vision.ocr.find_tesseract_cmd", return_value=None):
            ocr = OCR()
            assert ocr.tesseract_cmd is None
            with pytest.raises(pytesseract.TesseractNotFoundError):
                ocr.extract_text(Image.new("RGB", (10, 10)))
            with pytest.raises(pytesseract.TesseractNotFoundError):
                ocr.extract_text_with_boxes(Image.new("RGB", (10, 10)))

    def test_capture_region_passes_width_and_height_to_mss(self, tmp_path):
        """mss.grab() requires left/top/width/height rather than right/bottom."""
        from unittest.mock import MagicMock, patch
        from vision import screenshot

        fake_shot = MagicMock()
        fake_shot.size = (10, 10)
        fake_shot.rgb = b"\x00" * (10 * 10 * 3)

        fake_sct = MagicMock()
        fake_sct.grab.return_value = fake_shot
        fake_sct.__enter__.return_value = fake_sct

        with patch("vision.screenshot.SCREENSHOTS_DIR", tmp_path), \
             patch("vision.screenshot.mss.mss", return_value=fake_sct):
            screenshot.capture_region(100, 50, 500, 250, save=False, filename="reg.png")

        fake_sct.grab.assert_called_once_with({
            "left": 100,
            "top": 50,
            "width": 400,
            "height": 200,
        })