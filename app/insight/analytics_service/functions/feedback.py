"""Feedback: thumbs up and down on bot replies, over time and per prompt version and chat.

Each rating joins to the turn that wrote the rated message, so it can be split
by the persona, sampling and chat prompt versions that produced the reply.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from app.foundation.common_service.mathstats import mean, ratio
from app.insight.analytics_service.functions import buckets as analytics_buckets
from app.insight.analytics_service.models.query import AnalyticsQuery

__all__ = ["MIN_RATINGS", "VERSION_KEYS", "feedback"]

MIN_RATINGS = 10
VERSION_KEYS = {
    "persona": "persona_version_id",
    "sampling": "sampling_version_id",
    "chat_prompt": "chat_prompt_id",
}
_RECENT = 25


def _score(rows: list[dict[str, Any]]) -> dict[str, Any]:
    scores = [r["score"] for r in rows]
    up = sum(1 for s in scores if s > 0)
    down = sum(1 for s in scores if s < 0)
    return {
        "count": len(scores),
        "up": up,
        "down": down,
        "mean": mean(scores),
        "approval": ratio(up, up + down),
        "small_sample": len(scores) < MIN_RATINGS,
    }


def _grouped(rows: list[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    groups: dict[Any, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        if row[key] is not None:
            groups[row[key]].append(row)
    return [{"key": k, **_score(groups[k])} for k in sorted(groups)]


def _by_chat(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[row["chat_id"]].append(row)
    found = [
        {"chat_id": chat_id, "title": items[-1]["chat_title"], **_score(items)}
        for chat_id, items in groups.items()
    ]
    return sorted(found, key=lambda g: (-g["count"], g["chat_id"]))[:20]


def _recent(rows: list[dict[str, Any]], negative: bool) -> list[dict[str, Any]]:
    picked = [r for r in rows if (r["score"] < 0) == negative and r["score"] != 0]
    return [
        {
            "message_id": r["message_id"],
            "chat_id": r["chat_id"],
            "chat_title": r["chat_title"],
            "turn_id": r["turn_id"],
            "persona_version_id": r["persona_version_id"],
            "text": r["text"],
            "created_at": r["created_at"],
        }
        for r in reversed(picked[-_RECENT:])
    ]


def feedback(rows: list[dict[str, Any]], q: AnalyticsQuery) -> dict[str, Any]:
    """Totals, an up/down series, splits by version and chat, and recent rated replies."""
    series = analytics_buckets.count_series(
        rows, q, "created_at", {"up": lambda r: r["score"] > 0, "down": lambda r: r["score"] < 0}
    )
    return {
        "summary": _score(rows),
        "series": series,
        "by_version": {name: _grouped(rows, column) for name, column in VERSION_KEYS.items()},
        "by_chat": _by_chat(rows),
        "recent_negative": _recent(rows, negative=True),
        "recent_positive": _recent(rows, negative=False),
        "min_ratings": MIN_RATINGS,
    }
