"""Read-only row sources for analytics. Aggregation happens in ``analytics_service``.

At the expected scale (≤ 100k turns) loading the filtered rows and computing
buckets and percentiles in Python is fast enough and keeps the SQL simple.
"""

from __future__ import annotations

from typing import Any

from app.foundation.database_service.functions import connection

__all__ = ["AnalyticsRepository"]

_TURNS = """
SELECT t.id, t.chat_id, c.type AS chat_type, t.status, t.source, t.error_type,
       t.queued_at, t.started_at, t.finished_at, t.first_token_ms,
       t.prompt_tokens, t.completion_tokens,
       LENGTH(t.reasoning_text) AS reasoning_chars, LENGTH(t.output_text) AS output_chars,
       t.persona_version_id, t.sampling_version_id, t.chat_prompt_id,
       json_extract(t.settings_json, '$.sampling.enable_thinking') AS thinking,
       m.sender_user_id
FROM turns t
JOIN chats c ON c.id = t.chat_id
LEFT JOIN messages m ON m.id = t.trigger_message_id
WHERE t.queued_at >= ? AND t.queued_at < ?
  AND (? IS NULL OR t.chat_id = ?) AND (? IS NULL OR c.type = ?)
  AND t.source NOT IN ('playground', 'insight', 'draft')
ORDER BY t.queued_at
"""
_MESSAGES = """
SELECT m.id, m.chat_id, c.type AS chat_type, m.direction, m.origin, m.status, m.ignore_reason,
       m.sender_user_id, m.sent_at
FROM messages m JOIN chats c ON c.id = m.chat_id
WHERE m.sent_at >= ? AND m.sent_at < ?
  AND (? IS NULL OR m.chat_id = ?) AND (? IS NULL OR c.type = ?)
ORDER BY m.sent_at
"""
_FEEDBACK = """
SELECT f.score, f.created_at, f.message_id, m.chat_id, c.title AS chat_title, m.turn_id,
       SUBSTR(m.text, 1, 280) AS text,
       t.persona_version_id, t.sampling_version_id, t.chat_prompt_id
FROM feedback f
JOIN messages m ON m.id = f.message_id
JOIN chats c ON c.id = m.chat_id
LEFT JOIN turns t ON t.id = m.turn_id
WHERE f.created_at >= ? AND f.created_at < ?
  AND (? IS NULL OR m.chat_id = ?) AND (? IS NULL OR c.type = ?)
ORDER BY f.created_at
"""
_FIRST_SEEN = "SELECT id, first_seen_at FROM tg_users"
_CHAT_STATS = """
SELECT
  (SELECT COUNT(*) FROM messages WHERE chat_id = :c AND direction = 'in') AS inbound,
  (SELECT COUNT(*) FROM messages WHERE chat_id = :c AND direction = 'out') AS outbound,
  (SELECT COUNT(*) FROM messages WHERE chat_id = :c AND status = 'answered') AS answered,
  (SELECT COUNT(*) FROM messages WHERE chat_id = :c AND status = 'ignored') AS ignored,
  (SELECT COUNT(DISTINCT sender_user_id) FROM messages WHERE chat_id = :c) AS participants,
  (SELECT COUNT(*) FROM turns WHERE chat_id = :c AND status = 'failed') AS failed_turns,
  (SELECT COALESCE(SUM(prompt_tokens), 0) FROM turns WHERE chat_id = :c) AS prompt_tokens,
  (SELECT COALESCE(SUM(completion_tokens), 0) FROM turns WHERE chat_id = :c) AS completion_tokens
"""
_PARTICIPANTS = """
SELECT u.id, u.username, u.first_name, u.last_name, u.access, COUNT(m.id) AS messages
FROM messages m JOIN tg_users u ON u.id = m.sender_user_id
WHERE m.chat_id = ? GROUP BY u.id ORDER BY messages DESC LIMIT 50
"""
_LATENCIES = """
SELECT finished_at - queued_at AS total_ms FROM turns
WHERE chat_id = ? AND status = 'succeeded' AND source = 'telegram'
ORDER BY id DESC LIMIT 500
"""


def _rows(sql: str, params: tuple | dict) -> list[dict[str, Any]]:
    with connection.connect() as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]


class AnalyticsRepository:
    """Async row sources for the analytics domain; stateless."""

    async def turns(
        self, since: int, until: int, *, chat_id: int | None = None, chat_type: str | None = None
    ) -> list[dict[str, Any]]:
        """Turns from Telegram and operator sources (not playground, drafts or insights)."""
        params = (since, until, chat_id, chat_id, chat_type, chat_type)
        return await connection.run_sync(_rows, _TURNS, params)

    async def messages(
        self, since: int, until: int, *, chat_id: int | None = None, chat_type: str | None = None
    ) -> list[dict[str, Any]]:
        params = (since, until, chat_id, chat_id, chat_type, chat_type)
        return await connection.run_sync(_rows, _MESSAGES, params)

    async def feedback(
        self, since: int, until: int, *, chat_id: int | None = None, chat_type: str | None = None
    ) -> list[dict[str, Any]]:
        """Ratings with the rated message and the prompt versions of the turn that wrote it."""
        params = (since, until, chat_id, chat_id, chat_type, chat_type)
        return await connection.run_sync(_rows, _FEEDBACK, params)

    async def users_first_seen(self) -> dict[int, int]:
        rows = await connection.run_sync(_rows, _FIRST_SEEN, ())
        return {row["id"]: row["first_seen_at"] for row in rows}

    async def chat_stats(self, chat_id: int) -> dict[str, Any]:
        rows = await connection.run_sync(_rows, _CHAT_STATS, {"c": chat_id})
        latencies = await connection.run_sync(_rows, _LATENCIES, (chat_id,))
        return {**rows[0], "latencies_ms": [r["total_ms"] for r in latencies]}

    async def participants(self, chat_id: int) -> list[dict[str, Any]]:
        return await connection.run_sync(_rows, _PARTICIPANTS, (chat_id,))
