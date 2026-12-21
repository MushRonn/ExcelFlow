"""Element detector for AutoExcel.

Detects specific Excel Online interface elements using visual recognition.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

import cv2
import numpy as np

from vision.recognition import ImageRecognizer, MatchResult


@dataclass
class ElementLocation:
    """Location of a detected UI element."""
    name: str
    found: bool
    center: Optional[Tuple[int, int]] = None
    confidence: float = 0.0


class ElementDetector:
    """Detects Excel Online interface elements on screen."""

    def __init__(self, template_dir: Optional[str] = None) -> None:
        self.template_dir = template_dir
        self.recognizer = ImageRecognizer(threshold=0.75)
        self._element_cache: dict[str, ElementLocation] = {}

    def detect_element(
        self,
        screenshot_path: str,
        element_name: str,
        template_path: Optional[str] = None,
    ) -> ElementLocation:
        """Detect a UI element in a screenshot.

        If template_path is not provided, looks for it in the template directory.
        """
        if element_name in self._element_cache:
            cached = self._element_cache[element_name]
            # Re-detect on current screenshot (cache is just for the result structure)
            pass

        tmpl_path = template_path
        if tmpl_path is None and self.template_dir:
            from pathlib import Path
            tmpl_path = str(Path(self.template_dir) / f"{element_name}.png")

        if tmpl_path is None:
            return ElementLocation(name=element_name, found=False)

        result = self.recognizer.find_template(screenshot_path, tmpl_path)

        return ElementLocation(
            name=element_name,
            found=result.found,
            center=result.center,
            confidence=result.confidence,
        )

    def detect_multiple(
        self,
        screenshot_path: str,
        elements: dict[str, str],  # element_name -> template_path
    ) -> dict[str, ElementLocation]:
        """Detect multiple elements at once."""
        results = {}
        for name, tmpl_path in elements.items():
            results[name] = self.detect_element(screenshot_path, name, tmpl_path)
        return results

    def clear_cache(self) -> None:
        """Clear the element detection cache."""
        self._element_cache.clear()

    def locate_cell(
        self,
        screenshot_path: str,
        column: str,
        row: int,
    ) -> Optional[Tuple[int, int]]:
        """Estimate the screen position of a cell.

        This uses a grid-based estimation since cell positions are dynamic.
        Requires prior calibration of the cell grid origin and cell size.
        """
        # This would need calibration data; for now returns None
        # In production, this would use detected grid lines to compute position
        return None