"""Repository for ``audit_log``: one row per operator action."""

from __future__ import annotations

import json
from typing import Any

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.functions import connection

__all__ = ["AuditRepository"]


def _add(action: str, target_type: str | None, target_id: str | None, detail: str | None) -> int:
    with connection.write() as conn:
        cursor = conn.execute(
            "INSERT INTO audit_log (at, action, target_type, target_id, detail_json) "
            "VALUES (?, ?, ?, ?, ?)",
            (now_ms(), action, target_type, target_id, detail),
        )
    return int(cursor.lastrowid)


def _list(limit: int, before_id: int | None, action: str | None) -> list[dict[str, Any]]:
    with connection.connect() as conn:
        rows = conn.execute(
            "SELECT * FROM audit_log WHERE (? IS NULL OR id < ?) AND (? IS NULL OR action = ?) "
            "ORDER BY id DESC LIMIT ?",
            (before_id, before_id, action, action, limit),
        ).fetchall()
    return [{**dict(row), "detail": json.loads(row["detail_json"] or "null")} for row in rows]


class AuditRepository:
    """Async access to the audit log; stateless."""

    async def add(
        self,
        action: str,
        *,
        target_type: str | None = None,
        target_id: object = None,
        detail: dict[str, Any] | None = None,
    ) -> int:
        target = None if target_id is None else str(target_id)
        payload = None if detail is None else json.dumps(detail, default=str)
        return await connection.run_sync(_add, action, target_type, target, payload)

    async def list(
        self, *, limit: int = 100, before_id: int | None = None, action: str | None = None
    ) -> list[dict[str, Any]]:
        return await connection.run_sync(_list, limit, before_id, action)
