"""Read-only rows for the Overview "den" page: chats, people, messages and fun facts."""

from __future__ import annotations

from typing import Any

from app.foundation.database_service.functions import connection

__all__ = ["DenRepository"]

_CHATS = """
SELECT type, COUNT(*) AS n FROM chats WHERE left_at IS NULL GROUP BY type
"""
_PEOPLE = """
SELECT r.user_id, r.trust, r.level, r.feeling, r.opinion, r.interactions,
       COALESCE(u.first_name, u.username, CAST(u.id AS TEXT)) AS name, u.username
FROM relationships r JOIN tg_users u ON u.id = r.user_id
WHERE r.enabled = 1
"""
_MESSAGES = """
SELECT chat_id, sent_at, direction, sender_user_id FROM messages
WHERE deleted_at IS NULL ORDER BY chat_id, sent_at
"""
_TOTALS = """
SELECT
  (SELECT MIN(sent_at) FROM messages) AS first_message_at,
  (SELECT COUNT(*) FROM messages WHERE direction = 'in') AS messages_in,
  (SELECT COUNT(*) FROM messages WHERE direction = 'out' AND origin = 'bot') AS messages_out,
  (SELECT COUNT(*) FROM diary_entries) AS diary_entries,
  (SELECT COUNT(*) FROM soul_entries WHERE status = 'active') AS soul_entries
"""
_BOT_TEXTS = "SELECT text FROM messages WHERE direction = 'out' AND origin = 'bot'"
_CHATTIEST = """
SELECT COALESCE(u.first_name, u.username) AS name, COUNT(*) AS messages
FROM messages m JOIN tg_users u ON u.id = m.sender_user_id
WHERE m.direction = 'in' AND u.is_bot = 0
GROUP BY u.id ORDER BY messages DESC LIMIT 1
"""
_TOP_TOOL = """
SELECT tool_name AS name, COUNT(*) AS calls FROM tool_calls
GROUP BY tool_name ORDER BY calls DESC LIMIT 1
"""
_LAST_SAID = """
SELECT m.text, m.sent_at, c.title, c.type FROM messages m JOIN chats c ON c.id = m.chat_id
WHERE m.direction = 'out' AND m.origin = 'bot' AND m.deleted_at IS NULL
ORDER BY m.sent_at DESC LIMIT 1
"""
_TALKERS = """
SELECT COALESCE(u.first_name, u.username) AS name, COUNT(*) AS messages
FROM messages m JOIN tg_users u ON u.id = m.sender_user_id
WHERE m.direction = 'in' AND u.is_bot = 0 AND m.sent_at >= ?
GROUP BY u.id ORDER BY messages DESC LIMIT 5
"""
_TODAY = """
SELECT COUNT(*) AS messages, COUNT(DISTINCT sender_user_id) AS people
FROM messages WHERE direction = 'in' AND sent_at >= ?
"""
_MOOD = "SELECT AVG(score) AS mood, COUNT(*) AS n FROM message_sentiment WHERE created_at >= ?"
_DIARY = """
SELECT d.text, d.day, c.title, c.type FROM diary_entries d JOIN chats c ON c.id = d.chat_id
ORDER BY d.created_at DESC LIMIT 1
"""
_REPLY_MS = """
SELECT finished_at - queued_at AS ms FROM turns
WHERE status = 'succeeded' AND source = 'telegram' AND finished_at IS NOT NULL
ORDER BY id DESC LIMIT 500
"""


def _rows(sql: str, params: tuple = ()) -> list[dict[str, Any]]:
    with connection.connect() as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]


class DenRepository:
    """Async read queries for the den page; stateless."""

    async def chats(self) -> dict[str, int]:
        return {r["type"]: r["n"] for r in await connection.run_sync(_rows, _CHATS)}

    async def people(self) -> list[dict[str, Any]]:
        return await connection.run_sync(_rows, _PEOPLE)

    async def messages(self) -> list[dict[str, Any]]:
        """Every message's chat, time, direction and sender, by chat then time."""
        return await connection.run_sync(_rows, _MESSAGES)

    async def totals(self) -> dict[str, Any]:
        return (await connection.run_sync(_rows, _TOTALS))[0]

    async def bot_texts(self) -> list[str]:
        return [r["text"] for r in await connection.run_sync(_rows, _BOT_TEXTS)]

    async def chattiest(self) -> dict[str, Any] | None:
        rows = await connection.run_sync(_rows, _CHATTIEST)
        return rows[0] if rows else None

    async def top_tool(self) -> dict[str, Any] | None:
        rows = await connection.run_sync(_rows, _TOP_TOOL)
        return rows[0] if rows else None

    async def reply_times(self) -> list[int]:
        return [r["ms"] for r in await connection.run_sync(_rows, _REPLY_MS)]

    async def last_said(self) -> dict[str, Any] | None:
        rows = await connection.run_sync(_rows, _LAST_SAID)
        return rows[0] if rows else None

    async def talkers_since(self, since: int) -> list[dict[str, Any]]:
        return await connection.run_sync(_rows, _TALKERS, (since,))

    async def today(self, since: int) -> dict[str, Any]:
        counts = (await connection.run_sync(_rows, _TODAY, (since,)))[0]
        mood = (await connection.run_sync(_rows, _MOOD, (since,)))[0]
        return {**counts, "mood": mood["mood"], "scored": mood["n"]}

    async def latest_diary(self) -> dict[str, Any] | None:
        rows = await connection.run_sync(_rows, _DIARY)
        return rows[0] if rows else None
