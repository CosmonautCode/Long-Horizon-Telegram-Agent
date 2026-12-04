"""Load the rows for a query once and build each analytics view from them."""

from __future__ import annotations

from typing import Any

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.repositories import AnalyticsRepository
from app.insight.analytics_service.functions import compare as analytics_compare
from app.insight.analytics_service.functions import engagement as analytics_engagement
from app.insight.analytics_service.functions import feedback as analytics_feedback
from app.insight.analytics_service.functions import performance as analytics_performance
from app.insight.analytics_service.functions import traffic as analytics_traffic
from app.insight.analytics_service.models.query import AnalyticsQuery

__all__ = ["VIEWS", "build", "overview"]

VIEWS = (
    "traffic",
    "heatmap",
    "performance",
    "tokens",
    "reliability",
    "engagement",
    "feedback",
    "compare",
)
DAY = 86_400_000


async def build(
    repo: AnalyticsRepository,
    view: str,
    q: AnalyticsQuery,
    *,
    context_tokens: int,
    dimension: str = "sampling",
    ids: list[int] | None = None,
) -> dict[str, Any]:
    if view not in VIEWS:
        raise ValueError(f"view must be one of {VIEWS}")
    scope = {"chat_id": q.chat_id, "chat_type": q.chat_type}
    if view in ("traffic", "heatmap", "engagement", "reliability"):
        messages = await repo.messages(q.since, q.until, **scope)
    if view in ("performance", "tokens", "reliability", "compare"):
        turns = await repo.turns(q.since, q.until, **scope)
    if view == "traffic":
        return analytics_traffic.traffic(messages, await repo.users_first_seen(), q)
    if view == "heatmap":
        return analytics_traffic.heatmap(messages, q)
    if view == "performance":
        return analytics_performance.performance(turns, q)
    if view == "tokens":
        return analytics_performance.tokens(turns, q, context_tokens)
    if view == "reliability":
        return analytics_performance.reliability(turns, messages, q)
    if view == "engagement":
        feedback = await repo.feedback(q.since, q.until, **scope)
        return analytics_engagement.engagement(messages, feedback, q)
    if view == "feedback":
        return analytics_feedback.feedback(await repo.feedback(q.since, q.until, **scope), q)
    return analytics_compare.compare(turns, dimension, ids)


async def overview(repo: AnalyticsRepository, tz_offset_min: int) -> dict[str, Any]:
    """Today against the average of the 7 days before, plus 48 hourly buckets."""
    now = now_ms()
    offset = tz_offset_min * 60_000
    today = now - (now + offset) % DAY
    week_turns = await repo.turns(today - 7 * DAY, today)
    week_messages = await repo.messages(today - 7 * DAY, today)
    today_turns = await repo.turns(today, now + 1)
    today_messages = await repo.messages(today, now + 1)

    def tiles(turns, messages, days: int) -> dict[str, Any]:
        inbound = [m for m in messages if m["direction"] == "in"]
        metrics = analytics_performance.turn_metrics(turns)
        return {
            "inbound": len(inbound) / days,
            "outbound": (len(messages) - len(inbound)) / days,
            "chats": len({m["chat_id"] for m in messages}) / days,
            "users": len({m["sender_user_id"] for m in inbound if m["sender_user_id"]}) / days,
            "latency_p50": metrics["latency"]["p50"],
            "latency_p95": metrics["latency"]["p95"],
            "first_token_p50": metrics["first_token"]["p50"],
            "failure_rate": metrics["failure_rate"],
            "tokens": sum((t["prompt_tokens"] or 0) + (t["completion_tokens"] or 0) for t in turns)
            / days,
        }

    hourly = AnalyticsQuery(
        since=now - 2 * DAY, until=now + 1, bucket="hour", tz_offset_min=tz_offset_min
    )
    recent = await repo.messages(hourly.since, hourly.until)
    return {
        "today": tiles(today_turns, today_messages, 1),
        "week_avg": tiles(week_turns, week_messages, 7),
        "traffic_48h": analytics_traffic.traffic(recent, {}, hourly)["series"],
        "performance_48h": analytics_performance.performance(
            await repo.turns(hourly.since, hourly.until), hourly
        )["series"],
    }
