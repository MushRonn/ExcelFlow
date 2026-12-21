"""Task state tracking for AutoExcel."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class TaskStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class TaskState:
    """Detailed state of a task."""
    status: TaskStatus = TaskStatus.PENDING
    current_step: str = ""
    completed_steps: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    variables: dict[str, Any] = field(default_factory=dict)
    progress: float = 0.0

    def add_error(self, error: str) -> None:
        self.errors.append(error)

    def set_progress(self, value: float) -> None:
        self.progress = max(0.0, min(1.0, value))