"""In-memory fixed-window rate limiting for sensitive endpoints (single-process app).

Good enough for this SQLite single-instance deployment; replace with a shared store
if the app ever runs multi-process or behind multiple workers.

Only *failed* attempts consume budget — successful logins reveal nothing and must not
lock out legitimate users who authenticate repeatedly within the window.
"""
import threading
import time
from collections import deque


class FixedWindowRateLimiter:
    def __init__(self, max_attempts: int, window_seconds: float = 60.0):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._hits: dict[str, deque] = {}
        self._lock = threading.Lock()

    def is_blocked(self, key: str) -> bool:
        """Return True if `key` has exhausted its failure budget in the current window."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            attempts = self._hits.get(key)
            if not attempts:
                return False
            while attempts and attempts[0] < cutoff:
                attempts.popleft()
            return len(attempts) >= self.max_attempts

    def record_failure(self, key: str) -> None:
        """Record one failed attempt for `key`."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            attempts = self._hits.setdefault(key, deque())
            while attempts and attempts[0] < cutoff:
                attempts.popleft()
            attempts.append(now)
            # Bound memory: drop stale keys opportunistically
            if len(self._hits) > 10_000:
                for k in [k for k, v in self._hits.items() if not v or v[-1] < cutoff]:
                    del self._hits[k]

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
