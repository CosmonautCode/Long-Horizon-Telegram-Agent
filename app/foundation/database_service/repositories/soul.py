"""Repository for ``soul_entries``: core beliefs Yeena proposes and the operator approves."""

from __future__ import annotations

from typing import Any

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.errors import RecordNotFound
from app.foundation.database_service.functions import connection

__all__ = ["SoulRepository"]


def _rows(sql: str, params: tuple) -> list[dict[str, Any]]:
    with connection.connect() as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]


def _insert(text: str, status: str, turn_id: int | None, chat_id: int | None) -> dict[str, Any]:
    now = now_ms()
    decided = now if status != "pending" else None
    with connection.write() as conn:
        cursor = conn.execute(
            "INSERT INTO soul_entries (text, status, proposed_turn_id, proposed_chat_id, "
            "created_at, decided_at) VALUES (?, ?, ?, ?, ?, ?)",
            (text, status, turn_id, chat_id, now, decided),
        )
        row = conn.execute("SELECT * FROM soul_entries WHERE id = ?", (cursor.lastrowid,))
        return dict(row.fetchone())


def _decide(entry_id: int, status: str) -> dict[str, Any]:
    with connection.write() as conn:
        cursor = conn.execute(
            "UPDATE soul_entries SET status = ?, decided_at = ? WHERE id = ?",
            (status, now_ms(), entry_id),
        )
        if cursor.rowcount == 0:
            raise RecordNotFound(f"soul entry {entry_id}")
        return dict(conn.execute("SELECT * FROM soul_entries WHERE id = ?", (entry_id,)).fetchone())


class SoulRepository:
    """Async access to soul entries; stateless."""

    async def add(
        self, text: str, *, status: str, turn_id: int | None = None, chat_id: int | None = None
    ) -> dict[str, Any]:
        return await connection.run_sync(_insert, text, status, turn_id, chat_id)

    async def decide(self, entry_id: int, status: str) -> dict[str, Any]:
        return await connection.run_sync(_decide, entry_id, status)

    async def with_status(self, status: str) -> list[dict[str, Any]]:
        sql = "SELECT * FROM soul_entries WHERE status = ? ORDER BY id"
        return await connection.run_sync(_rows, sql, (status,))

    async def all(self, limit: int = 200) -> list[dict[str, Any]]:
        sql = "SELECT * FROM soul_entries ORDER BY id DESC LIMIT ?"
        return await connection.run_sync(_rows, sql, (limit,))
