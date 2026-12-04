"""Repository for ``scheduled_messages`` and chat ``summaries``."""

from __future__ import annotations

from typing import Any

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.errors import RecordNotFound
from app.foundation.database_service.functions import connection

__all__ = ["ScheduleRepository"]


def _rows(sql: str, params: tuple = ()) -> list[dict[str, Any]]:
    with connection.connect() as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]


def _one(sql: str, params: tuple) -> dict[str, Any]:
    with connection.write() as conn:
        row = conn.execute(sql, params).fetchone()
    if row is None:
        raise RecordNotFound("scheduled message or summary not found")
    return dict(row)


class ScheduleRepository:
    """Async access to scheduled messages and summaries; stateless."""

    async def add(
        self,
        *,
        chat_id: int,
        text: str,
        send_at: int,
        kind: str = "message",
        note: str | None = None,
    ) -> dict[str, Any]:
        """``kind`` ``message`` sends ``text`` as is; ``follow_up`` gives Yeena a fresh turn
        with ``note`` when it is due."""
        return await connection.run_sync(
            _one,
            "INSERT INTO scheduled_messages (chat_id, text, send_at, created_at, kind, note) "
            "VALUES (?, ?, ?, ?, ?, ?) RETURNING *",
            (chat_id, text, send_at, now_ms(), kind, note),
        )  # fmt: skip

    async def list(self, *, chat_id: int | None = None) -> list[dict[str, Any]]:
        return await connection.run_sync(
            _rows,
            "SELECT * FROM scheduled_messages WHERE (? IS NULL OR chat_id = ?) "
            "ORDER BY send_at DESC LIMIT 200",
            (chat_id, chat_id),
        )

    async def due(self, now: int) -> list[dict[str, Any]]:
        return await connection.run_sync(
            _rows,
            "SELECT * FROM scheduled_messages WHERE status = 'pending' AND send_at <= ? "
            "ORDER BY send_at",
            (now,),
        )

    async def finish(
        self, item_id: int, *, status: str, message_id: int | None = None, error: str | None = None
    ) -> dict[str, Any]:
        return await connection.run_sync(
            _one,
            "UPDATE scheduled_messages SET status = ?, message_id = ?, error = ? "
            "WHERE id = ? RETURNING *",
            (status, message_id, error, item_id),
        )

    async def cancel(self, item_id: int) -> dict[str, Any]:
        return await connection.run_sync(
            _one,
            "UPDATE scheduled_messages SET status = 'cancelled' "
            "WHERE id = ? AND status = 'pending' RETURNING *",
            (item_id,),
        )

    async def add_summary(
        self, *, chat_id: int, summary: str, topics_json: str, sentiment: float | None, count: int
    ) -> dict[str, Any]:
        return await connection.run_sync(
            _one,
            "INSERT INTO summaries (chat_id, summary, topics_json, sentiment, message_count, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?) RETURNING *",
            (chat_id, summary, topics_json, sentiment, count, now_ms()),
        )

    async def summaries(self, chat_id: int) -> list[dict[str, Any]]:
        return await connection.run_sync(
            _rows, "SELECT * FROM summaries WHERE chat_id = ? ORDER BY id DESC LIMIT 20", (chat_id,)
        )
