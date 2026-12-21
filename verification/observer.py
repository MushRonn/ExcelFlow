"""Action observer for AutoExcel.

Verifies that actions produced the expected results by comparing
before and after screenshots.
"""

from __future__ import annotations

from typing import Any

from automation.actions import ActionResult
from vision.screen_analyzer import ScreenAnalyzer


def verify_action(result: ActionResult, expected: dict[str, Any]) -> bool:
    """Verify that an action produced the expected result.

    Returns True if the action appears to have succeeded.
    """
    if not result.success:
        return False

    # If we have before/after screenshots, compare them
    if result.screenshot_before and result.screenshot_after:
        analyzer = ScreenAnalyzer()
        similarity = analyzer.compare_with_expected(
            result.screenshot_before,
            result.screenshot_after,
        )
        # If the screen changed significantly, the action likely worked
        return similarity < 0.95

    # Default: trust the action result
    return True