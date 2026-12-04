"""Repository for ``app_state``: process-wide switches and active-version pointers."""

from __future__ import annotations

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.functions import connection

__all__ = ["AppStateRepository"]

_SET = """
INSERT INTO app_state (key, value, updated_at) VALUES (?, ?, ?)
ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
"""


def _get(key: str) -> str | None:
    with connection.connect() as conn:
        row = conn.execute("SELECT value FROM app_state WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def _set(key: str, value: str) -> None:
    with connection.write() as conn:
        conn.execute(_SET, (key, value, now_ms()))


def _all() -> dict[str, str]:
    with connection.connect() as conn:
        rows = conn.execute("SELECT key, value FROM app_state ORDER BY key").fetchall()
    return {row["key"]: row["value"] for row in rows}


class AppStateRepository:
    """Async access to ``app_state``; stateless."""

    async def get(self, key: str) -> str | None:
        return await connection.run_sync(_get, key)

    async def set(self, key: str, value: str) -> None:
        await connection.run_sync(_set, key, value)

    async def all(self) -> dict[str, str]:
        return await connection.run_sync(_all)
