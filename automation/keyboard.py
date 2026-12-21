"""Keyboard controller for AutoExcel.

Provides robust keyboard input using PyAutoGUI with safety checks,
configurable typing speed, and context-aware pauses.
"""

from __future__ import annotations

import time
from typing import Optional, Union

import pyautogui

from safety.input_gate import input_gate
from safety.focus_guard import focus_guard


class KeyboardController:
    """Controls keyboard input with safety gating."""

    def __init__(self, typing_speed: float = 0.05) -> None:
        self.typing_speed = typing_speed
        pyautogui.FAILSAFE = True
        pyautogui.PAUSE = 0.1

    def _check_safety(self) -> None:
        """Verify safety conditions before keyboard input."""
        input_gate.check_and_raise()
        if not focus_guard.is_chrome_focused():
            raise RuntimeError("Chrome is not focused - cannot send keyboard input")

    def type_text(self, text: str, speed: Optional[float] = None) -> None:
        """Type text character by character with configurable speed."""
        self._check_safety()
        spd = speed if speed is not None else self.typing_speed
        pyautogui.write(text, interval=spd)

    def type_formula(self, formula: str) -> None:
        """Type an Excel formula (starts with =)."""
        self._check_safety()
        pyautogui.write(formula, interval=self.typing_speed)

    def press(self, key: str, presses: int = 1) -> None:
        """Press a key one or more times."""
        self._check_safety()
        pyautogui.press(key, presses=presses)

    def press_enter(self) -> None:
        """Press the Enter key."""
        self._check_safety()
        pyautogui.press("enter")
        time.sleep(0.3)

    def press_escape(self) -> None:
        """Press the Escape key."""
        self._check_safety()
        pyautogui.press("esc")

    def press_tab(self, presses: int = 1) -> None:
        """Press the Tab key."""
        self._check_safety()
        pyautogui.press("tab", presses=presses)
        time.sleep(0.2)

    def press_backspace(self, presses: int = 1) -> None:
        """Press the Backspace key."""
        self._check_safety()
        pyautogui.press("backspace", presses=presses)

    def press_delete(self) -> None:
        """Press the Delete key."""
        self._check_safety()
        pyautogui.press("delete")

    def press_home(self) -> None:
        """Press the Home key."""
        self._check_safety()
        pyautogui.press("home")

    def press_end(self) -> None:
        """Press the End key."""
        self._check_safety()
        pyautogui.press("end")

    def press_function(self, key_number: int) -> None:
        """Press a function key (F1-F12)."""
        self._check_safety()
        pyautogui.press(f"f{key_number}")

    def hotkey(self, *keys: str) -> None:
        """Press a combination of keys (e.g., ctrl+c, alt+tab)."""
        self._check_safety()
        pyautogui.hotkey(*keys)
        time.sleep(0.3)

    def ctrl(self, key: str) -> None:
        """Press Ctrl+key combination."""
        self._check_safety()
        pyautogui.hotkey("ctrl", key)
        time.sleep(0.3)

    def alt(self, key: str) -> None:
        """Press Alt+key combination."""
        self._check_safety()
        pyautogui.hotkey("alt", key)
        time.sleep(0.3)

    def shift(self, key: str) -> None:
        """Press Shift+key combination."""
        self._check_safety()
        pyautogui.hotkey("shift", key)
        time.sleep(0.3)

    def select_all(self) -> None:
        """Select all content (Ctrl+A)."""
        self.hotkey("ctrl", "a")

    def copy(self) -> None:
        """Copy selected content (Ctrl+C)."""
        self.hotkey("ctrl", "c")

    def paste(self) -> None:
        """Paste content (Ctrl+V)."""
        self.hotkey("ctrl", "v")

    def cut(self) -> None:
        """Cut selected content (Ctrl+X)."""
        self.hotkey("ctrl", "x")

    def undo(self) -> None:
        """Undo last action (Ctrl+Z)."""
        self.hotkey("ctrl", "z")

    def save(self) -> None:
        """Save current file (Ctrl+S)."""
        self.hotkey("ctrl", "s")

    def pause(self, seconds: float = 0.5) -> None:
        """Pause execution for the specified duration."""
        time.sleep(seconds)