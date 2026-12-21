"""OCR (Optical Character Recognition) for AutoExcel.

Uses pytesseract to extract text from screenshots.
"""

from __future__ import annotations

import pytesseract
from PIL import Image

from vision.screenshot import load_image


class OCR:
    """Optical Character Recognition engine."""

    def __init__(self, lang: str = "eng") -> None:
        self.lang = lang

    def extract_text(self, image_path_or_image) -> str:
        """Extract text from an image file or PIL Image."""
        if isinstance(image_path_or_image, str):
            image = load_image(image_path_or_image)
        else:
            image = image_path_or_image

        text = pytesseract.image_to_string(image, lang=self.lang)
        return text.strip()

    def extract_text_with_boxes(self, image_path_or_image) -> list[dict]:
        """Extract text with bounding boxes from an image."""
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