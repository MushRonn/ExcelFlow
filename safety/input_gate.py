"""Input gate for AutoExcel.

Controls whether automation input is allowed based on safety state.
"""

from __future__ import annotations

import threading
from typing import Optional

from safety.emergency_stop import EmergencyStop
from safety.controller import PauseController


class InputGate:
    """Gates all automation input based on safety state."""

    def __init__(
        self,
        emergency_stop: Optional[EmergencyStop] = None,
        pause_controller: Optional[PauseController] = None,
    ) -> None:
        self.emergency_stop = emergency_stop or EmergencyStop()
        self.pause_controller = pause_controller or PauseController()
        self._lock = threading.Lock()
        self._enabled = True

    def is_input_allowed(self) -> bool:
        """Check if automation input is currently allowed."""
        if not self._enabled:
            return False
        if self.emergency_stop.is_stopped():
            return False
        if self.pause_controller.is_paused():
            return False
        return True

    def acquire(self) -> bool:
        """Attempt to acquire permission for input.

        Blocks if paused, returns False if emergency stopped.
        """
        self.pause_controller.wait_if_paused()
        with self._lock:
            if self.emergency_stop.is_stopped() or not self._enabled:
                return False
            return True

    def release(self) -> None:
        """Release input permission (no-op, kept for API symmetry)."""
        pass

    def enable(self) -> None:
        """Enable the input gate."""
        with self._lock:
            self._enabled = True

    def disable(self) -> None:
        """Disable the input gate (blocks all input)."""
        with self._lock:
            self._enabled = False

    def check_and_raise(self) -> None:
        """Raise if input is not allowed."""
        from safety.emergency_stop import EmergencyStopException

        if self.emergency_stop.is_stopped():
            raise EmergencyStopException("Emergency stop is active")
        if not self.is_input_allowed():
            raise RuntimeError("Input is not allowed")


# Global input gate instance
input_gate = InputGate()