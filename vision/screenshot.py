"""Screenshot capture for AutoExcel.

Uses MSS for fast, cross-platform screen capture.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import mss
from PIL import Image

from config import SCREENSHOTS_DIR


def capture_screen(save: bool = True, filename: Optional[str] = None) -> str:
    """Capture the entire screen and optionally save it.

    Returns the file path of the saved screenshot.
    """
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

    if filename is None:
        import time
        filename = f"screenshot_{int(time.time() * 1000)}.png"

    filepath = str(SCREENSHOTS_DIR / filename)

    with mss.mss() as sct:
        monitor = sct.monitors[0]  # Full screen
        screenshot = sct.grab(monitor)
        img = Image.frombytes("RGB", screenshot.size, screenshot.rgb)

    if save:
        img.save(filepath)

    return filepath


def capture_region(
    left: int, top: int, right: int, bottom: int,
    save: bool = True, filename: Optional[str] = None,
) -> str:
    """Capture a specific region of the screen."""
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

    if filename is None:
        import time
        filename = f"region_{int(time.time() * 1000)}.png"

    filepath = str(SCREENSHOTS_DIR / filename)

    with mss.mss() as sct:
        monitor = {
            "left": left,
            "top": top,
            "width": right - left,
            "height": bottom - top,
        }
        screenshot = sct.grab(monitor)
        img = Image.frombytes("RGB", screenshot.size, screenshot.rgb)

    if save:
        img.save(filepath)

    return filepath


def load_image(filepath: str) -> Image.Image:
    """Load an image from file."""
    return Image.open(filepath)