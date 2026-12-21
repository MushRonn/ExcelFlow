"""Mouse controller for AutoExcel.

Provides robust mouse input using PyAutoGUI with safety checks.
"""

from __future__ import annotations

import time
from typing import Optional, Tuple

import pyautogui

from safety.input_gate import input_gate
from safety.focus_guard import focus_guard


class MouseController:
    """Controls mouse input with safety gating."""

    def __init__(self, speed: float = 1.0, click_delay: float = 0.5) -> None:
        self.speed = speed
        self.click_delay = click_delay
        pyautogui.FAILSAFE = True
        pyautogui.PAUSE = 0.1

    def _check_safety(self) -> None:
        """Verify safety conditions before mouse input."""
        input_gate.check_and_raise()
        if not focus_guard.is_chrome_focused():
            raise RuntimeError("Chrome is not focused - cannot send mouse input")

    def move(self, x: int, y: int, duration: Optional[float] = None) -> None:
        """Move the mouse to the specified coordinates."""
        self._check_safety()
        dur = duration if duration is not None else self.speed
        pyautogui.moveTo(x, y, duration=dur)

    def click(self, x: Optional[int] = None, y: Optional[int] = None, button: str = "left") -> None:
        """Click at the specified coordinates or current position."""
        self._check_safety()
        if x is not None and y is not None:
            pyautogui.click(x, y, button=button)
        else:
            pyautogui.click(button=button)
        time.sleep(self.click_delay)

    def double_click(self, x: Optional[int] = None, y: Optional[int] = None) -> None:
        """Double-click at the specified coordinates or current position."""
        self._check_safety()
        if x is not None and y is not None:
            pyautogui.doubleClick(x, y)
        else:
            pyautogui.doubleClick()
        time.sleep(self.click_delay)

    def right_click(self, x: Optional[int] = None, y: Optional[int] = None) -> None:
        """Right-click at the specified coordinates or current position."""
        self._check_safety()
        if x is not None and y is not None:
            pyautogui.rightClick(x, y)
        else:
            pyautogui.rightClick()
        time.sleep(self.click_delay)

    def drag(self, start_x: int, start_y: int, end_x: int, end_y: int, duration: Optional[float] = None) -> None:
        """Drag from start coordinates to end coordinates."""
        self._check_safety()
        dur = duration if duration is not None else self.speed
        pyautogui.moveTo(start_x, start_y)
        pyautogui.dragTo(end_x, end_y, duration=dur)
        time.sleep(self.click_delay)

    def scroll(self, clicks: int, x: Optional[int] = None, y: Optional[int] = None) -> None:
        """Scroll at the specified coordinates or current position."""
        self._check_safety()
        if x is not None and y is not None:
            pyautogui.scroll(clicks, x=x, y=y)
        else:
            pyautogui.scroll(clicks)
        time.sleep(0.2)

    def select_range(self, start_x: int, start_y: int, end_x: int, end_y: int) -> None:
        """Select a range by dragging from start to end."""
        self.move(start_x, start_y)
        pyautogui.dragTo(end_x, end_y, duration=self.speed)
        time.sleep(self.click_delay)

    def get_position(self) -> tuple[int, int]:
        """Get the current mouse position."""
        return pyautogui.position()

    def get_screen_size(self) -> tuple[int, int]:
        """Get the screen dimensions."""
        return pyautogui.size()