"""Event system for AutoExcel.

Provides a simple publish-subscribe event bus for decoupled communication
between modules.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

import threading


@dataclass
class Event:
    """An event emitted on the bus."""
    type: str
    data: dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=__import__("time").time)


class EventBus:
    """Simple pub-sub event bus."""

    def __init__(self) -> None:
        self._subscribers: dict[str, list[Callable[[Event], None]]] = {}
        self._lock = threading.Lock()

    def subscribe(self, event_type: str, callback: Callable[[Event], None]) -> None:
        with self._lock:
            self._subscribers.setdefault(event_type, []).append(callback)

    def unsubscribe(self, event_type: str, callback: Callable[[Event], None]) -> None:
        with self._lock:
            callbacks = self._subscribers.get(event_type, [])
            if callback in callbacks:
                callbacks.remove(callback)

    def emit(self, event: Event) -> None:
        callbacks: list[Callable[[Event], None]] = []
        with self._lock:
            callbacks = list(self._subscribers.get(event.type, []))

        for callback in callbacks:
            try:
                callback(event)
            except Exception:  # noqa: BLE001
                # Subscriber errors should not break the event bus
                pass