"""Repository for ``todo_items``: the operator's global and per-chat to-do lists."""

from __future__ import annotations

from typing import Any

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.errors import RecordNotFound
from app.foundation.database_service.functions import connection

__all__ = ["TodoRepository"]

_FIELDS = {"text", "status", "position"}


def _rows(sql: str, params: tuple) -> list[dict[str, Any]]:
    with connection.connect() as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]


def _get(conn, item_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM todo_items WHERE id = ?", (item_id,)).fetchone()
    if row is None:
        raise RecordNotFound(f"to-do item {item_id}")
    return dict(row)


def _add(scope: str, chat_id: int | None, text: str) -> dict[str, Any]:
    with connection.write() as conn:
        position = conn.execute(
            "SELECT COALESCE(MAX(position), -1) + 1 FROM todo_items "
            "WHERE scope = ? AND chat_id IS ?",
            (scope, chat_id),
        ).fetchone()[0]
        cursor = conn.execute(
            "INSERT INTO todo_items (scope, chat_id, text, position, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (scope, chat_id, text, position, now_ms()),
        )
        return _get(conn, cursor.lastrowid)


def _update(item_id: int, fields: dict[str, Any]) -> dict[str, Any]:
    unknown = set(fields) - _FIELDS
    if unknown:
        raise ValueError(f"unknown to-do fields: {sorted(unknown)}")
    if "status" in fields:
        fields["done_at"] = now_ms() if fields["status"] == "done" else None
    sets = ", ".join(f"{key} = :{key}" for key in fields)
    with connection.write() as conn:
        _get(conn, item_id)
        conn.execute(f"UPDATE todo_items SET {sets} WHERE id = :id", {**fields, "id": item_id})
        return _get(conn, item_id)


def _reorder(ids: list[int]) -> None:
    with connection.write() as conn:
        for position, item_id in enumerate(ids):
            conn.execute("UPDATE todo_items SET position = ? WHERE id = ?", (position, item_id))


def _delete(item_id: int) -> None:
    with connection.write() as conn:
        _get(conn, item_id)
        conn.execute("DELETE FROM todo_items WHERE id = ?", (item_id,))


class TodoRepository:
    """Async access to to-do items; stateless."""

    async def add(self, scope: str, chat_id: int | None, text: str) -> dict[str, Any]:
        return await connection.run_sync(_add, scope, chat_id, text)

    async def update(self, item_id: int, **fields: Any) -> dict[str, Any]:
        return await connection.run_sync(_update, item_id, fields)

    async def reorder(self, ids: list[int]) -> None:
        await connection.run_sync(_reorder, ids)

    async def delete(self, item_id: int) -> None:
        await connection.run_sync(_delete, item_id)

    async def list(self, scope: str, chat_id: int | None) -> list[dict[str, Any]]:
        sql = (
            "SELECT * FROM todo_items WHERE scope = ? AND chat_id IS ? "
            "ORDER BY status = 'done', position, id"
        )
        return await connection.run_sync(_rows, sql, (scope, chat_id))

    async def open_for(self, chat_id: int) -> list[dict[str, Any]]:
        """Open items: global first, then this chat's, each by position."""
        sql = (
            "SELECT * FROM todo_items WHERE status = 'open' AND "
            "(scope = 'global' OR (scope = 'chat' AND chat_id = ?)) "
            "ORDER BY scope = 'chat', position, id"
        )
        return await connection.run_sync(_rows, sql, (chat_id,))
