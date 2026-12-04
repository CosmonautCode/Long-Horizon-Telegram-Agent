"""Engagement: conversation sessions, return rate, follow-ups after bot replies, feedback."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from app.foundation.common_service.mathstats import mean, ratio, summary
from app.insight.analytics_service.functions import buckets as analytics_buckets
from app.insight.analytics_service.models.query import AnalyticsQuery

__all__ = ["DEFAULT_SESSION_GAP_MS", "engagement", "sessions"]

DEFAULT_SESSION_GAP_MS = 30 * 60_000


def sessions(messages: list[dict[str, Any]], gap_ms: int) -> list[dict[str, Any]]:
    """Split each chat's messages where the silence is longer than ``gap_ms``."""
    by_chat: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for m in sorted(messages, key=lambda m: m["sent_at"]):
        by_chat[m["chat_id"]].append(m)
    found = []
    for chat_id, rows in by_chat.items():
        current = [rows[0]]
        for m in rows[1:]:
            if m["sent_at"] - current[-1]["sent_at"] > gap_ms:
                found.append(_session(chat_id, current))
                current = []
            current.append(m)
        found.append(_session(chat_id, current))
    return found


def _session(chat_id: int, rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "chat_id": chat_id,
        "start": rows[0]["sent_at"],
        "minutes": (rows[-1]["sent_at"] - rows[0]["sent_at"]) / 60_000,
        "messages": len(rows),
        "user_messages": sum(r["direction"] == "in" for r in rows),
        "ends_with_bot": rows[-1]["direction"] == "out",
    }


def _follow_up_rate(messages: list[dict[str, Any]], window_ms: int = 10 * 60_000) -> float | None:
    """Share of bot replies that got a user message in the same chat within ``window_ms``."""
    by_chat: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for m in sorted(messages, key=lambda m: m["sent_at"]):
        by_chat[m["chat_id"]].append(m)
    replies = answered = 0
    for rows in by_chat.values():
        for i, m in enumerate(rows):
            if m["direction"] != "out" or m["origin"] != "bot":
                continue
            replies += 1
            later = rows[i + 1 : i + 6]
            answered += any(
                r["direction"] == "in" and r["sent_at"] - m["sent_at"] <= window_ms for r in later
            )
    return ratio(answered, replies)


def engagement(
    messages: list[dict[str, Any]],
    feedback: list[dict[str, Any]],
    q: AnalyticsQuery,
    gap_ms: int = DEFAULT_SESSION_GAP_MS,
) -> dict[str, Any]:
    found = sessions(messages, gap_ms)
    per_bucket = analytics_buckets.count_series(found, q, "start", {"sessions": lambda _s: True})
    users_by_day: dict[int, set[int]] = defaultdict(set)
    for m in messages:
        if m["direction"] == "in" and m["sender_user_id"]:
            users_by_day[m["sent_at"] // 86_400_000].add(m["sender_user_id"])
    days = sorted(users_by_day)
    returning = sum(
        len(users_by_day[d] & set().union(*(users_by_day[p] for p in days if d - 7 <= p < d)))
        for d in days
    )
    active = sum(len(users_by_day[d]) for d in days)
    scores = [f["score"] for f in feedback]
    return {
        "series": per_bucket,
        "sessions": {
            "count": len(found),
            "minutes": summary(s["minutes"] for s in found),
            "messages": summary(s["messages"] for s in found),
            "ends_with_bot": ratio(sum(s["ends_with_bot"] for s in found), len(found)),
        },
        "return_rate_7d": ratio(returning, active),
        "follow_up_rate": _follow_up_rate(messages),
        "feedback": {
            "count": len(scores),
            "mean": mean(scores),
            "negative": sum(1 for s in scores if s < 0),
        },
    }
