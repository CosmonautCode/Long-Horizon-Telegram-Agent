"""Traffic: messages in and out, why messages were ignored, active chats and users, top lists."""

from __future__ import annotations

from collections import Counter
from typing import Any

from app.insight.analytics_service.functions import buckets as analytics_buckets
from app.insight.analytics_service.models.query import AnalyticsQuery

__all__ = ["heatmap", "traffic"]


def _distinct_per_bucket(rows, q: AnalyticsQuery, key: str) -> list[int]:
    groups = analytics_buckets.group_by_bucket(rows, q, "sent_at")
    return [len({r[key] for r in groups[s] if r[key] is not None}) for s in sorted(groups)]


def traffic(
    messages: list[dict[str, Any]], first_seen: dict[int, int], q: AnalyticsQuery
) -> dict[str, Any]:
    inbound = [m for m in messages if m["direction"] == "in"]
    series = analytics_buckets.count_series(
        messages,
        q,
        "sent_at",
        {
            "answered": lambda m: m["direction"] == "in" and m["status"] == "answered",
            "ignored": lambda m: m["direction"] == "in" and m["status"] == "ignored",
            "failed": lambda m: m["direction"] == "in" and m["status"] == "failed",
            "outbound": lambda m: m["direction"] == "out",
            "operator": lambda m: m["origin"] == "operator",
        },
    )
    series["active_chats"] = _distinct_per_bucket(messages, q, "chat_id")
    series["active_users"] = _distinct_per_bucket(inbound, q, "sender_user_id")
    new_users = [{"sent_at": ts} for uid, ts in first_seen.items() if q.since <= ts < q.until]
    series["new_users"] = analytics_buckets.count_series(
        new_users, q, "sent_at", {"n": lambda _r: True}
    )["n"]
    ignored = Counter(m["ignore_reason"] or "unknown" for m in inbound if m["status"] == "ignored")
    top_chats = Counter(m["chat_id"] for m in inbound).most_common(10)
    top_users = Counter(m["sender_user_id"] for m in inbound if m["sender_user_id"]).most_common(10)
    return {
        "series": series,
        "summary": {
            "inbound": len(inbound),
            "outbound": len(messages) - len(inbound),
            "chats": len({m["chat_id"] for m in messages}),
            "users": len({m["sender_user_id"] for m in inbound if m["sender_user_id"]}),
            "new_users": len(new_users),
        },
        "ignored_by_reason": dict(ignored.most_common()),
        "top_chats": [{"chat_id": c, "messages": n} for c, n in top_chats],
        "top_users": [{"user_id": u, "messages": n} for u, n in top_users],
    }


def heatmap(messages: list[dict[str, Any]], q: AnalyticsQuery) -> dict[str, Any]:
    """Inbound messages by local weekday (0 = Monday) and hour: a 7 x 24 grid."""
    grid = [[0] * 24 for _ in range(7)]
    for m in messages:
        if m["direction"] != "in":
            continue
        local = (m["sent_at"] + q.offset_ms) // 1000
        days, seconds = divmod(local, 86_400)
        grid[(days + 3) % 7][seconds // 3600] += 1  # 1970-01-01 was a Thursday
    return {"grid": grid, "max": max(max(row) for row in grid)}
