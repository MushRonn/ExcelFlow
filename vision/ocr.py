"""OCR (Optical Character Recognition) for AutoExcel.

Uses pytesseract to extract text from screenshots.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Optional

import pytesseract
from PIL import Image

from config import TESSERACT_CMD
from vision.screenshot import load_image


_COMMON_WINDOWS_TESSERACT_PATHS = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
)


def find_tesseract_cmd(explicit_path: Optional[str] = None) -> Optional[str]:
    """Locate the Tesseract OCR executable.

    Search order:
    1. Explicit path argument or TESSERACT_CMD environment/config value.
    2. System PATH via shutil.which("tesseract").
    3. Standard Windows installation directories.
    """
    candidates: list[str] = []
    if explicit_path:
        candidates.append(explicit_path)
    if TESSERACT_CMD:
        candidates.append(TESSERACT_CMD)

    for candidate in candidates:
        if Path(candidate).is_file():
            return candidate

    on_path = shutil.which("tesseract")
    if on_path:
        return on_path

    for candidate in _COMMON_WINDOWS_TESSERACT_PATHS:
        if Path(candidate).is_file():
            return candidate

    local_app_data = os.getenv("LOCALAPPDATA", "")
    if local_app_data:
        local_candidate = str(Path(local_app_data) / "Programs" / "Tesseract-OCR" / "tesseract.exe")
        if Path(local_candidate).is_file():
            return local_candidate

    return None


class OCR:
    """Optical Character Recognition engine."""

    def __init__(self, lang: str = "eng", tesseract_cmd: Optional[str] = None) -> None:
        self.lang = lang
        self.tesseract_cmd = find_tesseract_cmd(tesseract_cmd)
        if self.tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = self.tesseract_cmd

    def _ensure_tesseract_available(self) -> None:
        """Raise TesseractNotFoundError with a clear message if missing."""
        if not self.tesseract_cmd:
            raise pytesseract.TesseractNotFoundError()

    def extract_text(self, image_path_or_image) -> str:
        """Extract text from an image file or PIL Image."""
        self._ensure_tesseract_available()
        if isinstance(image_path_or_image, str):
            image = load_image(image_path_or_image)
        else:
            image = image_path_or_image

        text = pytesseract.image_to_string(image, lang=self.lang)
        return text.strip()

    def extract_text_with_boxes(self, image_path_or_image) -> list[dict]:
        """Extract text with bounding boxes from an image."""
        self._ensure_tesseract_available()
        if isinstance(image_path_or_image, str):
            image = load_image(image_path_or_image)
        else:
            image = image_path_or_image

        data = pytesseract.image_to_data(image, lang=self.lang, output_type=pytesseract.Output.DICT)

        results = []
        for i in range(len(data["text"])):
            text = data["text"][i].strip()
            if text:
                results.append({
                    "text": text,
                    "left": data["left"][i],
                    "top": data["top"][i],
                    "width": data["width"][i],
                    "height": data["height"][i],
                    "confidence": data["conf"][i],
                })

        return results

    def find_text(self, image_path_or_image, target_text: str) -> list[dict]:
        """Find occurrences of target text in an image."""
        all_text = self.extract_text_with_boxes(image_path_or_image)
        matches = []
        for item in all_text:
            if target_text.lower() in item["text"].lower():
                matches.append(item)
        return matches