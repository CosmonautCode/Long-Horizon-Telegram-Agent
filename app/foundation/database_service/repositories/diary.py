"""Repository for ``diary_entries``: append-only, dated notes per chat."""

from __future__ import annotations

import sqlite3
from typing import Any

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.functions import connection

__all__ = ["DiaryRepository"]

_SELECT = """
SELECT d.id, d.chat_id, c.title AS chat_title, c.type AS chat_type, d.day, d.author, d.text,
       d.created_at {extra}
FROM diary_entries d JOIN chats c ON c.id = d.chat_id
"""
_ACTIVE_CHATS = """
SELECT DISTINCT c.id AS chat_id, c.title, c.type FROM messages m JOIN chats c ON c.id = m.chat_id
WHERE m.sent_at >= ? AND m.sent_at < ? AND m.deleted_at IS NULL AND m.direction = 'in'
"""
_ACTIVITY = """
SELECT c.id AS chat_id, c.title, c.type,
       SUM(m.direction = 'in') AS incoming, SUM(m.direction = 'out') AS replies,
       MAX(m.sent_at) AS last_at,
       MAX(CASE WHEN m.direction = 'in' THEN m.sent_at END) AS last_in_at,
       GROUP_CONCAT(DISTINCT CASE WHEN m.direction = 'in'
                                  THEN COALESCE(u.first_name, u.username) END) AS people
FROM messages m JOIN chats c ON c.id = m.chat_id
LEFT JOIN tg_users u ON u.id = m.sender_user_id
WHERE m.sent_at >= ? AND m.sent_at < ? AND m.deleted_at IS NULL AND m.origin != 'system'
GROUP BY c.id ORDER BY last_at DESC
"""
_DAY_MESSAGES = """
SELECT m.sent_at, m.text, m.direction, COALESCE(u.first_name, u.username, 'someone') AS who
FROM messages m LEFT JOIN tg_users u ON u.id = m.sender_user_id
WHERE m.chat_id = ? AND m.sent_at >= ? AND m.sent_at < ? AND m.deleted_at IS NULL
ORDER BY m.sent_at LIMIT ?
"""


def _rows(sql: str, params: tuple) -> list[dict[str, Any]]:
    with connection.connect() as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]


def _add(
    chat_id: int, day: str, author: str, text: str, embedding: bytes | None, covers: int | None
) -> int:
    blob = sqlite3.Binary(embedding) if embedding is not None else None
    with connection.write() as conn:
        cursor = conn.execute(
            "INSERT INTO diary_entries (chat_id, day, author, text, embedding, created_at, "
            "covers_until) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (chat_id, day, author, text, blob, now_ms(), covers),
        )
    return int(cursor.lastrowid)


def _delete(entry_id: int) -> bool:
    with connection.write() as conn:
        return conn.execute("DELETE FROM diary_entries WHERE id = ?", (entry_id,)).rowcount > 0


class DiaryRepository:
    """Async access to the diary; stateless. Entries are never edited (a trigger forbids it);
    the operator can delete one."""

    async def add(
        self,
        chat_id: int,
        day: str,
        author: str,
        text: str,
        embedding: bytes | None,
        covers_until: int | None = None,
    ) -> int:
        """``covers_until``: the time of the last message the entry summarises."""
        return await connection.run_sync(_add, chat_id, day, author, text, embedding, covers_until)

    async def covered_until(self, chat_id: int, day: str) -> int | None:
        """Up to when the day's daytime and manual entries for the chat summarise messages."""
        sql = (
            "SELECT MAX(COALESCE(covers_until, created_at)) AS t FROM diary_entries "
            "WHERE chat_id = ? AND day = ? AND author IN ('daytime', 'manual')"
        )
        rows = await connection.run_sync(_rows, sql, (chat_id, day))
        return rows[0]["t"] if rows else None

    async def activity(self, since: int, until: int) -> list[dict[str, Any]]:
        """Per chat since ``since``: messages in, his replies, who wrote, last message time."""
        return await connection.run_sync(_rows, _ACTIVITY, (since, until))

    async def since(self, since: int) -> list[dict[str, Any]]:
        sql = _SELECT.format(extra="") + " WHERE d.created_at >= ? ORDER BY d.created_at DESC"
        return await connection.run_sync(_rows, sql, (since,))

    async def recent(self, *, chat_id: int | None = None, limit: int = 200) -> list[dict[str, Any]]:
        sql = _SELECT.format(extra="") + (
            " WHERE (? IS NULL OR d.chat_id = ?) ORDER BY d.created_at DESC LIMIT ?"
        )
        return await connection.run_sync(_rows, sql, (chat_id, chat_id, limit))

    async def with_embeddings(self) -> list[dict[str, Any]]:
        sql = _SELECT.format(extra=", d.embedding") + " WHERE d.embedding IS NOT NULL"
        return await connection.run_sync(_rows, sql, ())

    async def active_chats(self, since: int, until: int) -> list[dict[str, Any]]:
        """Chats where someone wrote between ``since`` and ``until``: id, title, type."""
        return await connection.run_sync(_rows, _ACTIVE_CHATS, (since, until))

    async def messages(self, chat_id: int, since: int, until: int, limit: int) -> list[dict]:
        return await connection.run_sync(_rows, _DAY_MESSAGES, (chat_id, since, until, limit))

    async def delete(self, entry_id: int) -> bool:
        """Remove an entry. Entries can be deleted, never edited."""
        return await connection.run_sync(_delete, entry_id)

    async def has_entry(self, chat_id: int, day: str, author: str) -> bool:
        sql = "SELECT 1 FROM diary_entries WHERE chat_id = ? AND day = ? AND author = ? LIMIT 1"
        return bool(await connection.run_sync(_rows, sql, (chat_id, day, author)))
