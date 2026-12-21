"""Task manager for AutoExcel.

Creates and tracks tasks throughout their lifecycle.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any, Optional

from core.task_state import TaskState, TaskStatus


@dataclass
class Task:
    """Represents a user task."""
    id: str
    instruction: str
    state: TaskState = field(default_factory=TaskState)
    status: TaskStatus = TaskStatus.PENDING
    metadata: dict[str, Any] = field(default_factory=dict)


class TaskManager:
    """Manages task creation and lifecycle."""

    def __init__(self) -> None:
        self._tasks: dict[str, Task] = {}
        self._lock = __import__("threading").Lock()

    def create_task(self, instruction: str, metadata: Optional[dict[str, Any]] = None) -> Task:
        """Create a new task."""
        task_id = str(uuid.uuid4())
        task = Task(
            id=task_id,
            instruction=instruction,
            status=TaskStatus.PENDING,
            metadata=metadata or {},
        )
        with self._lock:
            self._tasks[task_id] = task
        return task

    def get_task(self, task_id: str) -> Optional[Task]:
        with self._lock:
            return self._tasks.get(task_id)

    def update_status(self, task_id: str, status: TaskStatus) -> None:
        with self._lock:
            task = self._tasks.get(task_id)
            if task:
                task.status = status

    def list_tasks(self) -> list[Task]:
        with self._lock:
            return list(self._tasks.values())