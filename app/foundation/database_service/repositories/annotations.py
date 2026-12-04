"""Repository for chat tags, message feedback and canned replies."""

from __future__ import annotations

from typing import Any

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.functions import connection

__all__ = ["AnnotationRepository"]


def _rows(sql: str, params: tuple = ()) -> list[dict[str, Any]]:
    with connection.connect() as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]


def _write(sql: str, params: tuple = ()) -> int:
    with connection.write() as conn:
        cursor = conn.execute(sql, params)
    return int(cursor.lastrowid or cursor.rowcount)


def _set_chat_tags(chat_id: int, tag_ids: list[int]) -> None:
    with connection.write() as conn:
        conn.execute("DELETE FROM chat_tags WHERE chat_id = ?", (chat_id,))
        conn.executemany(
            "INSERT INTO chat_tags (chat_id, tag_id) VALUES (?, ?)",
            [(chat_id, tag_id) for tag_id in tag_ids],
        )


class AnnotationRepository:
    """Async access to tags, feedback and canned replies; stateless."""

    async def tags(self) -> list[dict[str, Any]]:
        return await connection.run_sync(
            _rows,
            "SELECT t.*, COUNT(ct.chat_id) AS chats FROM tags t "
            "LEFT JOIN chat_tags ct ON ct.tag_id = t.id GROUP BY t.id ORDER BY t.name",
        )

    async def add_tag(self, name: str, color: str) -> int:
        return await connection.run_sync(
            _write, "INSERT INTO tags (name, color) VALUES (?, ?)", (name, color)
        )

    async def delete_tag(self, tag_id: int) -> None:
        await connection.run_sync(_write, "DELETE FROM tags WHERE id = ?", (tag_id,))

    async def set_chat_tags(self, chat_id: int, tag_ids: list[int]) -> None:
        await connection.run_sync(_set_chat_tags, chat_id, tag_ids)

    async def chat_tags(self) -> dict[int, list[int]]:
        rows = await connection.run_sync(_rows, "SELECT chat_id, tag_id FROM chat_tags")
        found: dict[int, list[int]] = {}
        for row in rows:
            found.setdefault(row["chat_id"], []).append(row["tag_id"])
        return found

    async def set_feedback(self, message_id: int, source: str, score: int) -> None:
        await connection.run_sync(
            _write,
            "INSERT INTO feedback (message_id, source, score, created_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(message_id, source) DO UPDATE SET score = excluded.score",
            (message_id, source, score, now_ms()),
        )

    async def clear_feedback(self, message_id: int, source: str) -> None:
        await connection.run_sync(
            _write, "DELETE FROM feedback WHERE message_id = ? AND source = ?", (message_id, source)
        )

    async def feedback_for_chat(self, chat_id: int) -> dict[int, int]:
        rows = await connection.run_sync(
            _rows,
            "SELECT f.message_id, SUM(f.score) AS score FROM feedback f "
            "JOIN messages m ON m.id = f.message_id WHERE m.chat_id = ? GROUP BY f.message_id",
            (chat_id,),
        )
        return {row["message_id"]: row["score"] for row in rows}

    async def canned(self) -> list[dict[str, Any]]:
        return await connection.run_sync(_rows, "SELECT * FROM canned_replies ORDER BY title")

    async def add_canned(self, title: str, text: str) -> int:
        return await connection.run_sync(
            _write, "INSERT INTO canned_replies (title, text) VALUES (?, ?)", (title, text)
        )

    async def delete_canned(self, canned_id: int) -> None:
        await connection.run_sync(_write, "DELETE FROM canned_replies WHERE id = ?", (canned_id,))
