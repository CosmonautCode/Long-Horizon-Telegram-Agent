"""Leaf time helper. Imports nothing from ``app`` so any layer may use it."""

from __future__ import annotations

import time

__all__ = ["now_ms"]


def now_ms() -> int:
    """Return the current UTC time as integer epoch milliseconds."""
    return time.time_ns() // 1_000_000
