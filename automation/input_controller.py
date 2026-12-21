"""Unified input controller for AutoExcel.

Combines mouse and keyboard controllers with a single safety-checked interface.
"""

from __future__ import annotations

from automation.mouse import MouseController
from automation.keyboard import KeyboardController


class InputController:
    """Unified controller for mouse and keyboard input."""

    def __init__(
        self,
        mouse_speed: float = 1.0,
        typing_speed: float = 0.05,
        click_delay: float = 0.5,
    ) -> None:
        self.mouse = MouseController(speed=mouse_speed, click_delay=click_delay)
        self.keyboard = KeyboardController(typing_speed=typing_speed)

    def click(self, x: int, y: int, button: str = "left") -> None:
        """Click at coordinates."""
        self.mouse.click(x, y, button=button)

    def double_click(self, x: int, y: int) -> None:
        """Double-click at coordinates."""
        self.mouse.double_click(x, y)

    def right_click(self, x: int, y: int) -> None:
        """Right-click at coordinates."""
        self.mouse.right_click(x, y)

    def move(self, x: int, y: int) -> None:
        """Move mouse to coordinates."""
        self.mouse.move(x, y)

    def drag(self, x1: int, y1: int, x2: int, y2: int) -> None:
        """Drag from one position to another."""
        self.mouse.drag(x1, y1, x2, y2)

    def type_text(self, text: str) -> None:
        """Type text."""
        self.keyboard.type_text(text)

    def press(self, key: str) -> None:
        """Press a key."""
        self.keyboard.press(key)

    def hotkey(self, *keys: str) -> None:
        """Press a key combination."""
        self.keyboard.hotkey(*keys)

    def scroll(self, clicks: int) -> None:
        """Scroll the mouse wheel."""
        self.mouse.scroll(clicks)

    def press_enter(self) -> None:
        """Press Enter."""
        self.keyboard.press_enter()

    def press_escape(self) -> None:
        """Press Escape."""
        self.keyboard.press_escape()

    def select_range(self, x1: int, y1: int, x2: int, y2: int) -> None:
        """Select a range by dragging."""
        self.mouse.select_range(x1, y1, x2, y2)