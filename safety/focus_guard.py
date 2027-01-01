"""Focus guard for AutoExcel.

Verifies that the target application (Chrome/Excel Online) is focused
before allowing automation input.
"""

from __future__ import annotations

import ctypes
import re
from typing import Optional

import pyautogui

# Exact normalized window-title segments that identify Excel / Excel Online.
# Matching whole title segments (split on " - ", " — ", " | ") prevents
# false positives like "How to use excel - YouTube - Google Chrome" or
# unrelated tabs like "Facebook - Google Chrome".
_EXCEL_TITLE_SEGMENTS = frozenset({
    "excel",
    "microsoft excel",
    "excel online",
    "microsoft excel online",
    "excel for the web",
    "microsoft 365 excel",
})

_CHROME_SUFFIX_RE = re.compile(r"(?:^|[\s\-—|])google chrome$", re.IGNORECASE)
_SEGMENT_SPLIT_RE = re.compile(r"\s+(?:-|—|\|)\s+")


def _split_title_segments(title: str) -> list[str]:
    """Split a window title into normalized non-empty segments."""
    return [seg.strip().lower() for seg in _SEGMENT_SPLIT_RE.split(title) if seg.strip()]


class FocusGuard:
    """Ensures automation only sends input to the correct window."""

    def __init__(self, target_window_title: Optional[str] = None) -> None:
        self.target_window_title = target_window_title or "Chrome"
        self._user32 = ctypes.windll.user32
        self._allowed_workbook_name: Optional[str] = None

    def set_active_workbook(self, workbook_name: Optional[str]) -> None:
        """Register an exact Excel Online workbook title for strict validation.

        Microsoft's newer Excel Online (excel.cloud.microsoft) titles the Chrome
        window '<WorkbookName> - Google Chrome' without an 'Excel' suffix.
        Setting this allows ONLY that exact workbook tab title (case-insensitive)
        while continuing to reject all other Chrome tabs.
        """
        if workbook_name and workbook_name.strip():
            self._allowed_workbook_name = workbook_name.strip().lower()
        else:
            self._allowed_workbook_name = None

    def clear_active_workbook(self) -> None:
        """Clear any explicitly authorized workbook name."""
        self._allowed_workbook_name = None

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
        """Check if the configured target window title substring is focused."""
        title = self.get_active_window_title()
        if not title or not title.strip():
            return False
        return self.target_window_title.lower() in title.lower()

    def is_chrome_focused(self) -> bool:
        """Check if Google Chrome is the active window (any tab)."""
        title = self.get_active_window_title()
        if not title or not title.strip():
            return False
        return bool(_CHROME_SUFFIX_RE.search(title.strip())) or self.target_window_title.lower() in title.lower()

    def is_excel_online_focused(self) -> bool:
        """Check strictly whether Excel Online is active in Google Chrome.

        Fails closed when the active window title is empty/unavailable or does
        not match a legitimate Chrome + Excel Online title structure.
        """
        title = self.get_active_window_title()
        if not title or not title.strip():
            return False
        stripped = title.strip()
        if not _CHROME_SUFFIX_RE.search(stripped):
            return False
        segments = _split_title_segments(stripped)
        if len(segments) >= 2 and segments[-2] in _EXCEL_TITLE_SEGMENTS:
            return True
        if (
            self._allowed_workbook_name
            and len(segments) == 2
            and segments[0] == self._allowed_workbook_name
        ):
            return True
        return False

    def is_excel_desktop_focused(self) -> bool:
        """Check strictly whether Microsoft Excel desktop app is active."""
        title = self.get_active_window_title()
        if not title or not title.strip():
            return False
        stripped = title.strip()
        if _CHROME_SUFFIX_RE.search(stripped):
            return False
        segments = _split_title_segments(stripped)
        return len(segments) >= 1 and segments[-1] in _EXCEL_TITLE_SEGMENTS

    def is_excel_focused(self) -> bool:
        """Check strictly whether Excel Online (Chrome) or Desktop Excel is focused.

        Fails closed on empty, unavailable, or non-Excel window titles.
        """
        return self.is_excel_online_focused() or self.is_excel_desktop_focused()

    def verify_focus(self, require_chrome: bool = True, require_excel: bool = False) -> bool:
        """Verify that the correct window is focused.

        When require_excel is True, strictly requires Excel Online (Chrome) or
        Microsoft Excel desktop rather than any arbitrary Chrome tab.
        Returns True if focus is acceptable, False otherwise.
        """
        if require_excel:
            return self.is_excel_focused()
        if require_chrome:
            return self.is_chrome_focused()
        return True

    def wait_for_focus(
        self,
        require_chrome: bool = True,
        timeout: float = 10.0,
        require_excel: bool = False,
    ) -> bool:
        """Wait until the target window is focused or timeout expires."""
        import time

        start = time.time()
        while time.time() - start < timeout:
            if self.verify_focus(require_chrome=require_chrome, require_excel=require_excel):
                return True
            time.sleep(0.2)
        return self.verify_focus(require_chrome=require_chrome, require_excel=require_excel)


# Global focus guard instance
focus_guard = FocusGuard()