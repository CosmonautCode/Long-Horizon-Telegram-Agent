"""Time buckets in the viewer's time zone, and series with empty buckets filled."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from app.insight.analytics_service.models.query import AnalyticsQuery

__all__ = ["bucket_of", "bucket_starts", "count_series", "group_by_bucket"]


def bucket_of(ts: int, q: AnalyticsQuery) -> int:
    """Start (UTC epoch ms) of the local bucket that holds ``ts``."""
    local = ts + q.offset_ms
    return local - local % q.bucket_ms - q.offset_ms


def bucket_starts(q: AnalyticsQuery) -> list[int]:
    starts, current = [], bucket_of(q.since, q)
    while current < q.until:
        starts.append(current)
        current += q.bucket_ms
    return starts


def group_by_bucket(
    rows: Iterable[dict[str, Any]], q: AnalyticsQuery, time_key: str
) -> dict[int, list[dict[str, Any]]]:
    groups: dict[int, list[dict[str, Any]]] = {start: [] for start in bucket_starts(q)}
    for row in rows:
        if row.get(time_key) is not None:
            groups.setdefault(bucket_of(row[time_key], q), []).append(row)
    return groups


def count_series(
    rows: Iterable[dict[str, Any]],
    q: AnalyticsQuery,
    time_key: str,
    series: dict[str, Callable[[dict[str, Any]], bool]],
) -> dict[str, Any]:
    """``{"t": [...bucket starts], name: [...counts]}`` for each predicate in ``series``."""
    groups = group_by_bucket(rows, q, time_key)
    starts = sorted(groups)
    result: dict[str, Any] = {"t": starts}
    for name, predicate in series.items():
        result[name] = [sum(1 for row in groups[s] if predicate(row)) for s in starts]
    return result
