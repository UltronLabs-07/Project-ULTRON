"""Emergency stop management for immediate halt of automated actions."""

from __future__ import annotations

import threading
import time
from typing import Callable

from utils.logger import get_logger

logger = get_logger("safety.emergency_stop")


class EmergencyStopException(RuntimeError):
    """Raised when an execution step is halted by the emergency stop control."""


class EmergencyStopManager:
    """Thread-safe emergency kill switch shared across GUI, AI, and computer control."""

    def __init__(self) -> None:
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._reason: str = ""
        self._callbacks: list[Callable[[str], None]] = []

    def register_callback(self, callback: Callable[[str], None]) -> None:
        """Register a listener invoked immediately when emergency stop triggers."""
        with self._lock:
            if callback not in self._callbacks:
                self._callbacks.append(callback)

    def trigger(self, reason: str = "Emergency Stop activated by user") -> None:
        """Activate emergency stop and notify all registered listeners."""
        with self._lock:
            self._reason = reason
            self._stop_event.set()
            callbacks = list(self._callbacks)
        logger.warning("EMERGENCY STOP TRIGGERED: %s", reason)
        for cb in callbacks:
            try:
                cb(reason)
            except Exception as exc:
                logger.error("Emergency stop callback error: %s", exc)

    def reset(self) -> None:
        """Clear emergency stop flag before starting a new user command."""
        with self._lock:
            self._reason = ""
            self._stop_event.clear()

    def is_triggered(self) -> bool:
        """Return True if emergency stop is currently active."""
        return self._stop_event.is_set()

    @property
    def reason(self) -> str:
        with self._lock:
            return self._reason

    def check_or_raise(self) -> None:
        """Raise EmergencyStopException if stop has been triggered."""
        if self._stop_event.is_set():
            raise EmergencyStopException(self.reason or "Execution halted by Emergency Stop")

    def interruptible_sleep(self, seconds: float, chunk: float = 0.05) -> None:
        """Sleep up to `seconds`, waking early and raising if emergency stop fires."""
        deadline = time.monotonic() + max(0.0, seconds)
        while True:
            self.check_or_raise()
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            time.sleep(min(chunk, remaining))
