"""Focus guard for AutoExcel.

Verifies that the target application (Chrome/Excel Online) is focused
before allowing automation input.
"""

from __future__ import annotations

import ctypes
from typing import Optional

import pyautogui


class FocusGuard:
    """Ensures automation only sends input to the correct window."""

    def __init__(self, target_window_title: Optional[str] = None) -> None:
        self.target_window_title = target_window_title or "Chrome"
        self._user32 = ctypes.windll.user32

    def get_active_window_title(self) -> str:
        """Get the title of the currently active window."""
        try:
            hwnd = self._user32.GetForegroundWindow()
            if hwnd == 0:
                return ""
            length = self._user32.GetWindowTextLengthW(hwnd)
            if length == 0:
                return ""
            buffer = ctypes.create_unicode_buffer(length + 1)
            self._user32.GetWindowTextW(hwnd, buffer, length + 1)
            return buffer.value
        except Exception:  # noqa: BLE001
            return ""

    def is_target_focused(self) -> bool:
        """Check if the target application window is focused."""
        title = self.get_active_window_title()
        return self.target_window_title.lower() in title.lower()

    def is_chrome_focused(self) -> bool:
        """Check if Chrome is the active window."""
        return self.is_target_focused()

    def verify_focus(self, require_chrome: bool = True) -> bool:
        """Verify that the correct window is focused.

        Returns True if focus is acceptable, False otherwise.
        """
        if require_chrome:
            return self.is_chrome_focused()
        return True

    def wait_for_focus(self, require_chrome: bool = True, timeout: float = 10.0) -> bool:
        """Wait until the target window is focused or timeout expires."""
        import time

        start = time.time()
        while time.time() - start < timeout:
            if self.verify_focus(require_chrome):
                return True
            time.sleep(0.2)
        return self.verify_focus(require_chrome)


# Global focus guard instance
focus_guard = FocusGuard()