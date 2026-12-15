"""Counts *failed* attempts per key inside a sliding window (used to throttle sign-in).

Kept in memory, like the chat registry and the map lookup limiter: the API runs as one
process. Several workers or servers would each keep their own counts, so a deployment
that scales out needs a shared store (Redis) or a gateway rule instead.
"""
import math
import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable, Hashable


class FailureLimiter:
    def __init__(
        self,
        limit: int,
        window: float,
        *,
        clock: Callable[[], float] = time.monotonic,
        max_keys: int = 10_000,
    ):
        self.limit, self.window, self.max_keys = limit, window, max_keys
        self._clock = clock
        self._hits: dict[Hashable, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _expire(self, key: Hashable, now: float) -> deque[float] | None:
        hits = self._hits.get(key)
        if hits is None:
            return None
        while hits and hits[0] <= now - self.window:
            hits.popleft()
        if not hits:
            del self._hits[key]
            return None
        return hits

    def retry_after(self, key: Hashable) -> int:
        """Seconds until `key` may try again; 0 when it is under the limit."""
        with self._lock:
            now = self._clock()
            hits = self._expire(key, now)
            if hits is None or len(hits) < self.limit:
                return 0
            return max(1, math.ceil(hits[0] + self.window - now))

    def record(self, key: Hashable) -> None:
        """Counts one failed attempt."""
        with self._lock:
            now = self._clock()
            if len(self._hits) >= self.max_keys:
                for stale in list(self._hits):  # keeps memory bounded under a flood of keys
                    self._expire(stale, now)
            self._hits[key].append(now)

    def reset(self, key: Hashable) -> None:
        with self._lock:
            self._hits.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()
