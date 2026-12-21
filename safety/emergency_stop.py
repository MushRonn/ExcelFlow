"""Emergency stop mechanism for AutoExcel.

Provides a global kill switch that immediately halts all automation.
Triggered by Ctrl+Alt+F12 hotkey.
"""

from __future__ import annotations

import threading
from typing import Callable, Optional

import pyautogui


class EmergencyStop:
    """Global emergency stop controller."""

    def __init__(self, hotkey: str = "ctrl+alt+f12") -> None:
        self.hotkey = hotkey
        self._stopped = False
        self._lock = threading.Lock()
        self._callbacks: list[Callable[[], None]] = []
        self._listener_thread: Optional[threading.Thread] = None
        self._running = False

    def is_stopped(self) -> bool:
        with self._lock:
            return self._stopped

    def trigger(self) -> None:
        """Trigger the emergency stop."""
        with self._lock:
            self._stopped = True
        for callback in self._callbacks:
            try:
                callback()
            except Exception:  # noqa: BLE001
                pass

    def reset(self) -> None:
        """Reset the emergency stop (allows resumption)."""
        with self._lock:
            self._stopped = False

    def register_callback(self, callback: Callable[[], None]) -> None:
        """Register a callback to be invoked when emergency stop is triggered."""
        self._callbacks.append(callback)

    def start_listener(self) -> None:
        """Start listening for the emergency stop hotkey."""
        if self._running:
            return
        self._running = True
        self._listener_thread = threading.Thread(target=self._listen, daemon=True)
        self._listener_thread.start()

    def stop_listener(self) -> None:
        """Stop the hotkey listener."""
        self._running = False

    def _listen(self) -> None:
        """Listen for the emergency stop hotkey."""
        import time
        while self._running:
            try:
                pyautogui.keyDown("ctrl")
                pyautogui.keyDown("alt")
                pyautogui.keyDown("f12")
                pyautogui.keyUp("f12")
                pyautogui.keyUp("alt")
                pyautogui.keyUp("ctrl")
            except Exception:  # noqa: BLE001
                pass
            time.sleep(0.1)

    def check_and_raise(self) -> None:
        """Check if emergency stop has been triggered and raise if so."""
        if self.is_stopped():
            raise EmergencyStopException("Emergency stop triggered")


class EmergencyStopException(Exception):
    """Raised when emergency stop is triggered."""
    pass