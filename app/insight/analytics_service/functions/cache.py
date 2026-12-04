"""A short-lived result cache so dashboards that refresh often do not recompute.

Module-level state: key → (expires_at, value).
"""

from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from typing import Any

__all__ = ["TTL_SECONDS", "cached", "reset"]

TTL_SECONDS = 15.0
MAX_ENTRIES = 256

_entries: dict[tuple, tuple[float, Any]] = {}


def reset() -> None:
    _entries.clear()


async def cached(key: tuple, compute: Callable[[], Awaitable[Any]]) -> Any:
    now = time.monotonic()
    hit = _entries.get(key)
    if hit is not None and hit[0] > now:
        return hit[1]
    value = await compute()
    if len(_entries) >= MAX_ENTRIES:
        _entries.clear()
    _entries[key] = (now + TTL_SECONDS, value)
    return value
