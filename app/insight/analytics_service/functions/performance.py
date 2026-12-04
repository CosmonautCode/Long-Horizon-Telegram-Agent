"""Performance and model metrics: latency split, tokens, reasoning share, failures."""

from __future__ import annotations

from collections import Counter
from typing import Any

from app.foundation.common_service.mathstats import mean, percentile, ratio, summary
from app.insight.analytics_service.functions import buckets as analytics_buckets
from app.insight.analytics_service.models.query import AnalyticsQuery

__all__ = ["performance", "reliability", "tokens", "turn_metrics"]


def _total(t: dict[str, Any]) -> int | None:
    return t["finished_at"] - t["queued_at"] if t["finished_at"] else None


def _queue(t: dict[str, Any]) -> int | None:
    return t["started_at"] - t["queued_at"] if t["started_at"] else None


def _tps(t: dict[str, Any]) -> float | None:
    if not (t["finished_at"] and t["started_at"] and t["completion_tokens"]):
        return None
    seconds = (t["finished_at"] - t["started_at"]) / 1000
    return t["completion_tokens"] / seconds if seconds > 0 else None


def _model_turns(turns: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [t for t in turns if t["source"] == "telegram"]


def turn_metrics(turns: list[dict[str, Any]]) -> dict[str, Any]:
    """The compact metric set used by overview tiles and comparisons."""
    model = _model_turns(turns)
    done = [t for t in model if t["status"] == "succeeded"]
    reasoning = sum(t["reasoning_chars"] or 0 for t in done)
    output = sum(t["output_chars"] or 0 for t in done)
    return {
        "turns": len(model),
        "failure_rate": ratio(sum(t["status"] == "failed" for t in model), len(model)),
        "latency": summary(_total(t) for t in done),
        "first_token": summary(t["first_token_ms"] for t in done),
        "prompt_tokens": mean(t["prompt_tokens"] for t in done),
        "completion_tokens": mean(t["completion_tokens"] for t in done),
        "reasoning_share": ratio(reasoning, reasoning + output),
        "reply_chars": mean(t["output_chars"] for t in done),
        "interventions": sum(t["source"] in ("operator", "scheduled") for t in turns),
    }


def performance(turns: list[dict[str, Any]], q: AnalyticsQuery) -> dict[str, Any]:
    done = [t for t in _model_turns(turns) if t["status"] == "succeeded"]
    groups = analytics_buckets.group_by_bucket(done, q, "queued_at")
    starts = sorted(groups)
    series: dict[str, Any] = {"t": starts}
    for name, fn, pct in (
        ("total_p50", _total, 50),
        ("total_p95", _total, 95),
        ("queue_p50", _queue, 50),
        ("first_token_p50", lambda t: t["first_token_ms"], 50),
        ("first_token_p95", lambda t: t["first_token_ms"], 95),
    ):
        series[name] = [percentile((fn(t) for t in groups[s]), pct) for s in starts]
    series["tokens_per_s"] = [mean(_tps(t) for t in groups[s]) for s in starts]
    slowest = sorted(done, key=lambda t: _total(t) or 0, reverse=True)[:20]
    return {
        "series": series,
        "summary": {
            "total": summary(_total(t) for t in done),
            "queue": summary(_queue(t) for t in done),
            "first_token": summary(t["first_token_ms"] for t in done),
            "tokens_per_s": summary(_tps(t) for t in done),
        },
        "scatter": [[t["prompt_tokens"], _total(t)] for t in done if t["prompt_tokens"]][:2000],
        "slowest": [
            {"turn_id": t["id"], "chat_id": t["chat_id"], "total_ms": _total(t)} for t in slowest
        ],
    }


def tokens(turns: list[dict[str, Any]], q: AnalyticsQuery, context_tokens: int) -> dict[str, Any]:
    done = [t for t in _model_turns(turns) if t["status"] == "succeeded"]
    groups = analytics_buckets.group_by_bucket(done, q, "queued_at")
    starts = sorted(groups)
    usage = [ratio(t["prompt_tokens"] or 0, context_tokens) for t in done]
    thinking = {
        label: turn_metrics([t for t in done if bool(t["thinking"]) is flag])
        for label, flag in (("on", True), ("off", False))
    }
    lengths = Counter(min((t["output_chars"] or 0) // 200, 10) * 200 for t in done)
    return {
        "series": {
            "t": starts,
            "prompt": [sum(t["prompt_tokens"] or 0 for t in groups[s]) for s in starts],
            "completion": [sum(t["completion_tokens"] or 0 for t in groups[s]) for s in starts],
        },
        "context_use": summary(usage),
        "context_over_85": sum(1 for u in usage if u and u > 0.85),
        "thinking": thinking,
        "reply_length_histogram": dict(sorted(lengths.items())),
    }


def reliability(
    turns: list[dict[str, Any]], messages: list[dict[str, Any]], q: AnalyticsQuery
) -> dict[str, Any]:
    model = _model_turns(turns)
    series = analytics_buckets.count_series(
        model,
        q,
        "queued_at",
        {
            "failed": lambda t: t["status"] == "failed",
            "all": lambda _t: True,
            "rate_limited": lambda t: t["error_type"] == "LlmRateLimitedError",
            "cancelled": lambda t: t["status"] == "cancelled",
        },
    )
    errors = Counter(t["error_type"] for t in model if t["status"] == "failed")
    sends = Counter(m["status"] for m in messages if m["direction"] == "out")
    return {
        "series": series,
        "errors_by_type": dict(errors.most_common()),
        "send_status": dict(sends),
        "failure_rate": ratio(sum(series["failed"]), sum(series["all"])),
    }
