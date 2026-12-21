"""Pause/resume mechanism for AutoExcel.

Triggered by Ctrl+Alt+F11 hotkey.
"""

from __future__ import annotations

import threading
from typing import Callable, Optional


class PauseController:
    """Controls pause/resume state for the automation engine."""

    def __init__(self, hotkey: str = "ctrl+alt+f11") -> None:
        self.hotkey = hotkey
        self._paused = False
        self._lock = threading.Lock()
        self._pause_event = threading.Event()
        self._pause_event.set()  # not paused by default
        self._callbacks: list[Callable[[bool], None]] = []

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

    def _notify(self, paused: bool) -> None:
        for callback in self._callbacks:
            try:
                callback(paused)
            except Exception:  # noqa: BLE001
                pass