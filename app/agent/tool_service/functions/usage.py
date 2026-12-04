"""Tool use statistics from stored tool calls: per tool totals and a per-day series."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

__all__ = ["DAY_MS", "ToolUsage", "per_tool", "series"]

DAY_MS = 86_400_000
ToolUsage = dict[str, dict[str, Any]]


def per_tool(rows: list[dict[str, Any]]) -> ToolUsage:
    """``{tool: {calls, retries, no_result, chats, last_called_at}}``."""
    found: ToolUsage = {}
    chats: dict[str, set[int]] = defaultdict(set)
    for row in rows:
        name = row["tool_name"]
        entry = found.setdefault(
            name, {"calls": 0, "retries": 0, "no_result": 0, "chats": 0, "last_called_at": None}
        )
        entry["calls"] += 1
        entry["retries"] += row["outcome"] == "retried"
        entry["no_result"] += row["outcome"] == "no_result"
        entry["last_called_at"] = max(entry["last_called_at"] or 0, row["called_at"])
        chats[name].add(row["chat_id"])
    for name, entry in found.items():
        entry["chats"] = len(chats[name])
    return found


def series(
    rows: list[dict[str, Any]], since: int, until: int, tz_offset_min: int = 0
) -> dict[str, Any]:
    """Calls per local day for each tool: ``{"t": [day starts], tool: [counts]}``."""
    offset = tz_offset_min * 60_000

    def day(ts: int) -> int:
        local = ts + offset
        return local - local % DAY_MS - offset

    starts, current = [], day(since)
    while current < until:
        starts.append(current)
        current += DAY_MS
    counts: dict[str, Counter[int]] = defaultdict(Counter)
    for row in rows:
        counts[row["tool_name"]][day(row["called_at"])] += 1
    return {"t": starts, **{name: [c[s] for s in starts] for name, c in sorted(counts.items())}}
