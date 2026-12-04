"""Repository for ``person_links``: how two people Yeena knows are related (plan 07).

A pair is stored once, with the smaller user id first.
"""

from __future__ import annotations

from typing import Any

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.functions import connection

__all__ = ["PersonLinkRepository"]

_UPSERT = """
INSERT INTO person_links (user_a, user_b, kind, reason, source, source_chat_id, source_user_id,
                          created_at, updated_at)
VALUES (:a, :b, :kind, :reason, :source, :chat, :user, :now, :now)
ON CONFLICT(user_a, user_b) DO UPDATE SET kind = excluded.kind, reason = excluded.reason,
  source = excluded.source, source_chat_id = excluded.source_chat_id,
  source_user_id = excluded.source_user_id, updated_at = excluded.updated_at
RETURNING *
"""
_ALL = """
SELECT l.*, COALESCE(a.first_name, a.username, CAST(a.id AS TEXT)) AS name_a,
       COALESCE(b.first_name, b.username, CAST(b.id AS TEXT)) AS name_b
FROM person_links l
JOIN tg_users a ON a.id = l.user_a
JOIN tg_users b ON b.id = l.user_b
ORDER BY l.updated_at DESC
"""


def _pair(a: int, b: int) -> tuple[int, int]:
    return (a, b) if a < b else (b, a)


def _rows(sql: str, params: dict | tuple = ()) -> list[dict[str, Any]]:
    with connection.connect() as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]


def _one(sql: str, params: dict | tuple) -> dict[str, Any] | None:
    with connection.write() as conn:
        row = conn.execute(sql, params).fetchone()
    return dict(row) if row is not None else None


def _write(sql: str, params: dict | tuple) -> int:
    with connection.write() as conn:
        return conn.execute(sql, params).rowcount


class PersonLinkRepository:
    """Async access to person-to-person links; stateless."""

    async def upsert(
        self,
        user_one: int,
        user_two: int,
        kind: str,
        reason: str | None,
        *,
        source: str,
        source_chat_id: int | None = None,
        source_user_id: int | None = None,
    ) -> dict[str, Any]:
        """Add the link, or replace the kind and reason of the pair's link."""
        a, b = _pair(user_one, user_two)
        params = {"a": a, "b": b, "kind": kind, "reason": reason, "source": source,
                  "chat": source_chat_id, "user": source_user_id, "now": now_ms()}  # fmt: skip
        return await connection.run_sync(_one, _UPSERT, params)

    async def get(self, link_id: int) -> dict[str, Any] | None:
        rows = await connection.run_sync(
            _rows, "SELECT * FROM person_links WHERE id = ?", (link_id,)
        )
        return rows[0] if rows else None

    async def get_pair(self, user_one: int, user_two: int) -> dict[str, Any] | None:
        rows = await connection.run_sync(
            _rows, "SELECT * FROM person_links WHERE user_a = ? AND user_b = ?",
            _pair(user_one, user_two),
        )  # fmt: skip
        return rows[0] if rows else None

    async def all(self) -> list[dict[str, Any]]:
        """Every link with both first names, newest change first."""
        return await connection.run_sync(_rows, _ALL)

    async def update(self, link_id: int, kind: str, reason: str | None) -> bool:
        sql = "UPDATE person_links SET kind = ?, reason = ?, source = 'operator', updated_at = ? "
        sql += "WHERE id = ?"
        return bool(await connection.run_sync(_write, sql, (kind, reason, now_ms(), link_id)))

    async def delete(self, link_id: int) -> bool:
        sql = "DELETE FROM person_links WHERE id = ?"
        return bool(await connection.run_sync(_write, sql, (link_id,)))
