"""Window manager for AutoExcel.

Handles window focus, enumeration, and platform-specific window operations.
"""

from __future__ import annotations

import ctypes
from typing import Optional, List, Tuple

import pyautogui


class WindowInfo:
    """Information about a window."""

    def __init__(self, hwnd: int, title: str, class_name: str = "") -> None:
        self.hwnd = hwnd
        self.title = title
        self.class_name = class_name

    def __repr__(self) -> str:
        return f"WindowInfo(hwnd={self.hwnd}, title='{self.title}')"


class WindowManager:
    """Manages window focus and enumeration on Windows."""

    def __init__(self) -> None:
        self._user32 = ctypes.windll.user32
        self._kernel32 = ctypes.windll.kernel32

    def get_active_window(self) -> Optional[WindowInfo]:
        """Get the currently active window."""
        hwnd = self._user32.GetForegroundWindow()
        if hwnd == 0:
            return None

        length = self._user32.GetWindowTextLengthW(hwnd)
        buffer = ctypes.create_unicode_buffer(length + 1)
        self._user32.GetWindowTextW(hwnd, buffer, length + 1)

        class_length = self._user32.GetClassNameW(hwnd, buffer, 0) if length > 0 else 0
        class_buffer = ctypes.create_unicode_buffer(256)
        self._user32.GetClassNameW(hwnd, class_buffer, 256)

        return WindowInfo(hwnd=hwnd, title=buffer.value, class_name=class_buffer.value)

    def get_all_windows(self) -> List[WindowInfo]:
        """Enumerate all top-level windows."""
        windows: List[WindowInfo] = []

        def callback(hwnd, lparam):
            if self._user32.IsWindowVisible(hwnd):
                length = self._user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buffer = ctypes.create_unicode_buffer(length + 1)
                    self._user32.GetWindowTextW(hwnd, buffer, length + 1)
                    class_buffer = ctypes.create_unicode_buffer(256)
                    self._user32.GetClassNameW(hwnd, class_buffer, 256)
                    windows.append(WindowInfo(hwnd=hwnd, title=buffer.value, class_name=class_buffer.value))
            return True

        # WNDENUMPROC type
        WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int))
        self._user32.EnumWindows(WNDENUMPROC(callback), 0)
        return windows

    def find_window(self, title_contains: str) -> Optional[WindowInfo]:
        """Find a window whose title contains the given text."""
        for window in self.get_all_windows():
            if title_contains.lower() in window.title.lower():
                return window
        return None

    def focus_window(self, hwnd: int) -> bool:
        """Bring a window to the foreground by handle."""
        try:
            self._user32.SetForegroundWindow(hwnd)
            return True
        except Exception:  # noqa: BLE001
            return False

    def focus_by_title(self, title_contains: str) -> bool:
        """Focus a window by its title."""
        window = self.find_window(title_contains)
        if window:
            return self.focus_window(window.hwnd)
        return False

    def get_active_title(self) -> str:
        """Get the title of the active window."""
        window = self.get_active_window()
        return window.title if window else ""

    def is_chrome_active(self) -> bool:
        """Check if Chrome is the active window."""
        title = self.get_active_title()
        return "chrome" in title.lower()

    def maximize_window(self, hwnd: int) -> bool:
        """Maximize a window."""
        SW_MAXIMIZE = 3
        try:
            self._user32.ShowWindow(hwnd, SW_MAXIMIZE)
            return True
        except Exception:  # noqa: BLE001
            return False

    def get_window_rect(self, hwnd: int) -> Optional[Tuple[int, int, int, int]]:
        """Get the bounding rectangle of a window."""
        rect = ctypes.wintypes.RECT()
        if self._user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return (rect.left, rect.top, rect.right, rect.bottom)
        return None