"""Analytics math on fixed rows: buckets in a time zone, percentiles, sessions, comparisons."""

from app.foundation.common_service.mathstats import percentile
from app.insight.analytics_service import get_analytics_manager
from app.insight.analytics_service.functions import (
    buckets,
    compare,
    engagement,
    feedback,
    performance,
    traffic,
)
from app.insight.analytics_service.models import AnalyticsQuery

H = 3_600_000
DAY = 24 * H
T0 = 1_700_000_000_000 - 1_700_000_000_000 % DAY  # a UTC midnight


def _msg(i, at, direction="in", status=None, chat=1, user=7, reason=None, origin=None):
    status = status or ("answered" if direction == "in" else "sent")
    return {
        "id": i,
        "chat_id": chat,
        "chat_type": "private",
        "direction": direction,
        "origin": origin or ("user" if direction == "in" else "bot"),
        "status": status,
        "ignore_reason": reason,
        "sender_user_id": user if direction == "in" else None,
        "sent_at": at,
    }


def _turn(i, queued, total_ms, *, status="succeeded", sampling=1, thinking=1, source="telegram"):
    return {
        "id": i,
        "chat_id": 1,
        "chat_type": "private",
        "status": status,
        "source": source,
        "error_type": None if status == "succeeded" else "LlmUnavailableError",
        "queued_at": queued,
        "started_at": queued + 100,
        "finished_at": queued + total_ms,
        "first_token_ms": 300,
        "prompt_tokens": 500,
        "completion_tokens": 50,
        "reasoning_chars": 100,
        "output_chars": 300,
        "persona_version_id": 1,
        "sampling_version_id": sampling,
        "chat_prompt_id": None,
        "thinking": thinking,
        "sender_user_id": 7,
    }


def test_buckets_follow_the_viewer_time_zone():
    q = AnalyticsQuery(since=T0, until=T0 + 2 * DAY, bucket="day", tz_offset_min=-300)  # UTC-5
    assert buckets.bucket_of(T0 + 4 * H, q) == T0 - DAY + 5 * H  # 23:00 local, previous day
    assert len(buckets.bucket_starts(q)) == 3


def test_percentile_interpolates_and_skips_missing():
    assert percentile([10, 20, 30, 40, None], 50) == 25
    assert percentile([], 95) is None


def test_traffic_counts_statuses_and_ignore_reasons():
    q = AnalyticsQuery(since=T0, until=T0 + DAY, bucket="hour")
    rows = [
        _msg(1, T0 + H),
        _msg(2, T0 + H + 1, "out"),
        _msg(3, T0 + 2 * H, status="ignored", reason="not_mentioned", chat=-5, user=8),
    ]
    result = traffic.traffic(rows, {7: T0 + 10}, q)
    assert result["summary"] == {
        "inbound": 2,
        "outbound": 1,
        "chats": 2,
        "users": 2,
        "new_users": 1,
    }
    assert result["ignored_by_reason"] == {"not_mentioned": 1}
    assert result["series"]["answered"][1] == 1 and result["series"]["ignored"][2] == 1


def test_heatmap_places_messages_by_local_weekday_and_hour():
    q = AnalyticsQuery(since=T0, until=T0 + DAY, bucket="hour", tz_offset_min=60)
    grid = traffic.heatmap([_msg(1, T0 + 5 * H)], q)["grid"]
    weekday = ((T0 // DAY) + 3) % 7
    assert grid[weekday][6] == 1 and grid[weekday][5] == 0


def test_sessions_split_on_long_silence():
    rows = [_msg(1, T0), _msg(2, T0 + 60_000, "out"), _msg(3, T0 + 2 * H)]
    found = engagement.sessions(rows, gap_ms=30 * 60_000)
    assert [s["messages"] for s in found] == [2, 1]
    assert found[0]["ends_with_bot"] is True


def test_performance_percentiles_and_slowest():
    q = AnalyticsQuery(since=T0, until=T0 + DAY, bucket="day")
    turns = [_turn(i, T0 + i * H, total) for i, total in enumerate([1000, 2000, 3000, 9000])]
    result = performance.performance(turns, q)
    assert result["summary"]["total"]["p50"] == 2500
    assert result["slowest"][0]["total_ms"] == 9000


def test_compare_groups_by_sampling_version_and_flags_small_samples():
    turns = [_turn(1, T0, 1000, sampling=1), _turn(2, T0, 3000, sampling=2, status="failed")]
    groups = compare.compare(turns, "sampling")["groups"]
    assert [g["key"] for g in groups] == [1, 2]
    assert groups[1]["failure_rate"] == 1.0 and all(g["small_sample"] for g in groups)


async def test_overview_and_views_run_on_an_empty_database(db):
    manager = get_analytics_manager()
    overview = await manager.overview(tz_offset_min=0)
    assert overview["today"]["inbound"] == 0
    q = AnalyticsQuery(since=T0, until=T0 + DAY)
    for view in (
        "traffic",
        "heatmap",
        "performance",
        "tokens",
        "reliability",
        "engagement",
        "feedback",
        "compare",
    ):
        assert isinstance(await manager.view(view, q), dict)


def _rating(score, at, *, persona=1, chat=1, message=1):
    return {
        "score": score,
        "created_at": at,
        "message_id": message,
        "chat_id": chat,
        "chat_title": f"chat {chat}",
        "turn_id": message,
        "text": f"reply {message}",
        "persona_version_id": persona,
        "sampling_version_id": 1,
        "chat_prompt_id": None,
    }


def test_feedback_splits_ratings_by_persona_version_and_lists_bad_replies():
    rows = [
        _rating(1, T0 + H, persona=1, message=1),
        _rating(1, T0 + 2 * H, persona=2, message=2),
        _rating(-1, T0 + 3 * H, persona=2, message=3, chat=2),
    ]
    d = feedback.feedback(rows, AnalyticsQuery(since=T0, until=T0 + DAY))
    assert (d["summary"]["up"], d["summary"]["down"]) == (2, 1)
    personas = {g["key"]: g["approval"] for g in d["by_version"]["persona"]}
    assert personas == {1: 1.0, 2: 0.5}
    assert d["by_version"]["chat_prompt"] == []
    assert [r["message_id"] for r in d["recent_negative"]] == [3]
    assert d["series"]["up"] == [2] and d["series"]["down"] == [1]
