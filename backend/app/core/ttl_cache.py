"""A small in-memory cache for numbers that are the same for everyone.

The database is remote (about 0.2 seconds per query), so Home doesn't work out the same
popularity and trust numbers on every visit. Per process, like the chat registry: the API
runs as one worker. Only plain values go in here, never database objects.
"""
from __future__ import annotations

import threading
import time
from collections.abc import Callable, Hashable
from typing import Any

TTL_SECONDS = 60.0  # tests set this to 0, so every call is fresh

_lock = threading.Lock()
_values: dict[Hashable, tuple[float, Any]] = {}


def remember[T](key: Hashable, make: Callable[[], T]) -> T:
    """The remembered value for `key`, or a new one from `make()`."""
    with _lock:
        found = _values.get(key)
    if found is not None and time.monotonic() - found[0] < TTL_SECONDS:
        return found[1]
    value = make()
    with _lock:
        _values[key] = (time.monotonic(), value)
    return value


def due(key: Hashable) -> bool:
    """True at most once per TTL: for upkeep that needn't run on every request."""
    with _lock:
        found = _values.get(key)
        if found is not None and time.monotonic() - found[0] < TTL_SECONDS:
            return False
        _values[key] = (time.monotonic(), None)
        return True


def clear() -> None:
    with _lock:
        _values.clear()
