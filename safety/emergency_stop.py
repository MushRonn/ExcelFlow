"""Emergency stop mechanism for AutoExcel.

Provides a global kill switch that immediately halts all automation.
Triggered by Ctrl+Alt+F12 hotkey.
"""

from __future__ import annotations

import ctypes
import sys
import threading
import time
from typing import Callable, Optional


# Win32 virtual-key codes for Ctrl+Alt+F12
_VK_CONTROL = 0x11
_VK_MENU = 0x12
_VK_F12 = 0x7B


def _is_hotkey_pressed(vk_key: int) -> bool:
    """Return True if Ctrl+Alt+<vk_key> is currently held down on Windows."""
    if sys.platform != "win32":
        return False
    user32 = ctypes.windll.user32
    return bool(
        (user32.GetAsyncKeyState(_VK_CONTROL) & 0x8000)
        and (user32.GetAsyncKeyState(_VK_MENU) & 0x8000)
        and (user32.GetAsyncKeyState(vk_key) & 0x8000)
    )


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
        for callback in list(self._callbacks):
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
        """Start listening passively for the emergency stop hotkey (Ctrl+Alt+F12)."""
        with self._lock:
            if self._running:
                return
            self._running = True
            self._listener_thread = threading.Thread(
                target=self._listen,
                name="EmergencyStopListener",
                daemon=True,
            )
            self._listener_thread.start()

    def stop_listener(self) -> None:
        """Stop the hotkey listener and wait briefly for it to exit."""
        with self._lock:
            self._running = False
            thread = self._listener_thread
            self._listener_thread = None
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=1.0)

    def _listen(self) -> None:
        """Passively poll for Ctrl+Alt+F12 without synthesizing key presses."""
        was_pressed = False
        while self._running:
            try:
                pressed = _is_hotkey_pressed(_VK_F12)
                if pressed and not was_pressed:
                    self.trigger()
                was_pressed = pressed
            except Exception:  # noqa: BLE001
                pass
            time.sleep(0.05)

    def check_and_raise(self) -> None:
        """Check if emergency stop has been triggered and raise if so."""
        if self.is_stopped():
            raise EmergencyStopException("Emergency stop triggered")


class EmergencyStopException(Exception):
    """Raised when emergency stop is triggered."""
    pass