"""A small limit on what the den page may write to the log: at most 30 reports a minute.

Module-level state: the times of recent reports.
"""

from __future__ import annotations

import time
from collections import deque

__all__ = ["allow", "reset"]

_LIMIT, _WINDOW = 30, 60.0
_times: deque[float] = deque()


def reset() -> None:
    _times.clear()


def allow() -> bool:
    now = time.monotonic()
    while _times and now - _times[0] > _WINDOW:
        _times.popleft()
    if len(_times) >= _LIMIT:
        return False
    _times.append(now)
    return True
