"""Small statistics helpers. A leaf module: it imports nothing from ``app``."""

from __future__ import annotations

import math
from collections.abc import Iterable

__all__ = ["mean", "percentile", "ratio", "summary"]


def percentile(values: Iterable[float | None], q: float) -> float | None:
    """Linear-interpolated percentile (``q`` in 0..100). ``None`` values are skipped."""
    data = sorted(v for v in values if v is not None)
    if not data:
        return None
    if len(data) == 1:
        return float(data[0])
    rank = (len(data) - 1) * q / 100.0
    low, high = math.floor(rank), math.ceil(rank)
    return float(data[low] + (data[high] - data[low]) * (rank - low))


def mean(values: Iterable[float | None]) -> float | None:
    data = [v for v in values if v is not None]
    return sum(data) / len(data) if data else None


def ratio(part: float, whole: float) -> float | None:
    return part / whole if whole else None


def summary(values: Iterable[float | None]) -> dict[str, float | int | None]:
    data = [v for v in values if v is not None]
    return {
        "n": len(data),
        "p50": percentile(data, 50),
        "p90": percentile(data, 90),
        "p95": percentile(data, 95),
        "max": max(data) if data else None,
        "mean": mean(data),
    }
