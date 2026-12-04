"""Repository for ``person_aliases``: the other names people go by."""

from __future__ import annotations

from typing import Any

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.functions import connection

__all__ = ["AliasRepository"]


def _rows(sql: str, params: tuple) -> list[dict[str, Any]]:
    with connection.connect() as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]


def _write(sql: str, params: tuple) -> int:
    with connection.write() as conn:
        return conn.execute(sql, params).rowcount


class AliasRepository:
    """Async access to aliases; stateless. Aliases compare case-insensitively."""

    async def add(self, user_id: int, alias: str, source: str) -> None:
        sql = (
            "INSERT OR IGNORE INTO person_aliases (user_id, alias, source, created_at) "
            "VALUES (?, ?, ?, ?)"
        )
        await connection.run_sync(_write, sql, (user_id, alias, source, now_ms()))

    async def remove(self, user_id: int, alias: str) -> bool:
        sql = "DELETE FROM person_aliases WHERE user_id = ? AND alias = ?"
        return bool(await connection.run_sync(_write, sql, (user_id, alias)))

    async def for_user(self, user_id: int) -> list[str]:
        sql = "SELECT alias FROM person_aliases WHERE user_id = ? ORDER BY created_at"
        return [r["alias"] for r in await connection.run_sync(_rows, sql, (user_id,))]

    async def all(self) -> dict[int, list[str]]:
        rows = await connection.run_sync(
            _rows, "SELECT user_id, alias FROM person_aliases ORDER BY created_at", ()
        )
        found: dict[int, list[str]] = {}
        for row in rows:
            found.setdefault(row["user_id"], []).append(row["alias"])
        return found

    async def find(self, alias: str) -> list[int]:
        sql = "SELECT DISTINCT user_id FROM person_aliases WHERE alias = ?"
        return [r["user_id"] for r in await connection.run_sync(_rows, sql, (alias.strip(),))]
