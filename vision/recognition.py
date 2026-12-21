"""Image recognition for AutoExcel.

Uses OpenCV for template matching and visual element detection.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

import cv2
import numpy as np

from vision.screenshot import load_image


@dataclass
class MatchResult:
    """Result of a template match."""
    found: bool
    confidence: float
    center: Optional[Tuple[int, int]] = None
    top_left: Optional[Tuple[int, int]] = None


class ImageRecognizer:
    """Template-based image recognition using OpenCV."""

    def __init__(self, threshold: float = 0.8) -> None:
        self.threshold = threshold

    def find_template(
        self,
        screenshot_path: str,
        template_path: str,
    ) -> MatchResult:
        """Find a template image within a screenshot."""
        screenshot = load_image(screenshot_path)
        template = load_image(template_path)

        # Convert to OpenCV format
        screen_cv = cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2BGR)
        template_cv = cv2.cvtColor(np.array(template), cv2.COLOR_RGB2BGR)

        # Template matching
        result = cv2.matchTemplate(screen_cv, template_cv, cv2.TM_CCOEFF_NORMED)
        min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)

        if max_val >= self.threshold:
            h, w = template_cv.shape[:2]
            center_x = max_loc[0] + w // 2
            center_y = max_loc[1] + h // 2
            return MatchResult(
                found=True,
                confidence=float(max_val),
                center=(center_x, center_y),
                top_left=max_loc,
            )

        return MatchResult(found=False, confidence=float(max_val))

    def find_all_templates(
        self,
        screenshot_path: str,
        template_path: str,
        max_results: int = 10,
    ) -> list[MatchResult]:
        """Find all occurrences of a template in a screenshot."""
        screenshot = load_image(screenshot_path)
        template = load_image(template_path)

        screen_cv = cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2BGR)
        template_cv = cv2.cvtColor(np.array(template), cv2.COLOR_RGB2BGR)

        result = cv2.matchTemplate(screen_cv, template_cv, cv2.TM_CCOEFF_NORMED)

        locations = np.where(result >= self.threshold)
        matches = []

        for pt in zip(*locations[::-1])[:max_results]:
            h, w = template_cv.shape[:2]
            center_x = pt[0] + w // 2
            center_y = pt[1] + h // 2
            confidence = float(result[pt[1], pt[0]])
            matches.append(MatchResult(
                found=True,
                confidence=confidence,
                center=(center_x, center_y),
                top_left=pt,
            ))

        return matches

    def compare_images(self, path1: str, path2: str) -> float:
        """Compare two images and return a similarity score (0-1)."""
        img1 = load_image(path1)
        img2 = load_image(path2)

        # Resize to same dimensions
        img1 = img1.resize((200, 200))
        img2 = img2.resize((200, 200))

        arr1 = cv2.cvtColor(np.array(img1), cv2.COLOR_RGB2GRAY)
        arr2 = cv2.cvtColor(np.array(img2), cv2.COLOR_RGB2GRAY)

        # Use structural similarity
        diff = cv2.absdiff(arr1, arr2)
        similarity = 1.0 - (np.mean(diff) / 255.0)
        return float(max(0.0, min(1.0, similarity)))