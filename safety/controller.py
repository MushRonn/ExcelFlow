"""Pause/resume mechanism for AutoExcel.

Triggered by Ctrl+Alt+F11 hotkey.
"""

from __future__ import annotations

import ctypes
import sys
import threading
import time
from typing import Callable, Optional


# Win32 virtual-key codes for Ctrl+Alt+F11
_VK_CONTROL = 0x11
_VK_MENU = 0x12
_VK_F11 = 0x7A


def _is_pause_hotkey_pressed() -> bool:
    """Return True if Ctrl+Alt+F11 is currently held down on Windows."""
    if sys.platform != "win32":
        return False
    user32 = ctypes.windll.user32
    return bool(
        (user32.GetAsyncKeyState(_VK_CONTROL) & 0x8000)
        and (user32.GetAsyncKeyState(_VK_MENU) & 0x8000)
        and (user32.GetAsyncKeyState(_VK_F11) & 0x8000)
    )


class PauseController:
    """Controls pause/resume state for the automation engine."""

    def __init__(self, hotkey: str = "ctrl+alt+f11") -> None:
        self.hotkey = hotkey
        self._paused = False
        self._lock = threading.Lock()
        self._pause_event = threading.Event()
        self._pause_event.set()  # not paused by default
        self._callbacks: list[Callable[[bool], None]] = []
        self._listener_thread: Optional[threading.Thread] = None
        self._running = False

    def is_paused(self) -> bool:
        with self._lock:
            return self._paused

    def pause(self) -> None:
        """Pause automation."""
        with self._lock:
            self._paused = True
        self._pause_event.clear()
        self._notify(True)

    def resume(self) -> None:
        """Resume automation."""
        with self._lock:
            self._paused = False
        self._pause_event.set()
        self._notify(False)

    def toggle(self) -> None:
        """Toggle pause state."""
        if self.is_paused():
            self.resume()
        else:
            self.pause()

    def wait_if_paused(self) -> None:
        """Block if currently paused."""
        self._pause_event.wait()

    def register_callback(self, callback: Callable[[bool], None]) -> None:
        """Register a callback invoked with the new paused state."""
        self._callbacks.append(callback)

    def start_listener(self) -> None:
        """Start listening passively for the pause/resume hotkey (Ctrl+Alt+F11)."""
        with self._lock:
            if self._running:
                return
            self._running = True
            self._listener_thread = threading.Thread(
                target=self._listen,
                name="PauseHotkeyListener",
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
        """Passively poll for Ctrl+Alt+F11 with edge detection."""
        was_pressed = False
        while self._running:
            try:
                pressed = _is_pause_hotkey_pressed()
                if pressed and not was_pressed:
                    self.toggle()
                was_pressed = pressed
            except Exception:  # noqa: BLE001
                pass
            time.sleep(0.05)

    def _notify(self, paused: bool) -> None:
        for callback in list(self._callbacks):
            try:
                callback(paused)
            except Exception:  # noqa: BLE001
                pass