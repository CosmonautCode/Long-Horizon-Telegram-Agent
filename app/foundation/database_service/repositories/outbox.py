"""Repository for ``outbox``: messages Yeena wants to send to another chat (plan 07)."""

from __future__ import annotations

from typing import Any

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.functions import connection

__all__ = ["OUTBOX_STATUSES", "OutboxRepository"]

OUTBOX_STATUSES = ("pending", "sent", "rejected", "failed", "expired")

_INSERT = """
INSERT INTO outbox (source_chat_id, source_user_id, target_chat_id, text, why, on_request,
                    status, turn_id, created_at)
VALUES (:source_chat_id, :source_user_id, :target_chat_id, :text, :why, :on_request,
        :status, :turn_id, :created_at)
RETURNING *
"""
_LIST = """
SELECT o.*, t.title AS target_title, t.type AS target_type,
       s.title AS source_title, s.type AS source_type,
       COALESCE(u.first_name, u.username) AS source_user_name
FROM outbox o
JOIN chats t ON t.id = o.target_chat_id
LEFT JOIN chats s ON s.id = o.source_chat_id
LEFT JOIN tg_users u ON u.id = o.source_user_id
WHERE (:status IS NULL OR o.status = :status)
  AND (:chat IS NULL OR o.target_chat_id = :chat)
ORDER BY o.created_at DESC LIMIT :limit
"""
_COUNT = """
SELECT COUNT(*) AS n FROM outbox
WHERE created_at >= :since AND status IN ('pending', 'sent')
  AND (:chat IS NULL OR target_chat_id = :chat)
"""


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


class OutboxRepository:
    """Async access to the Outbox; stateless."""

    async def add(
        self,
        *,
        source_chat_id: int | None,
        source_user_id: int | None,
        target_chat_id: int,
        text: str,
        why: str | None,
        on_request: bool,
        status: str,
        turn_id: int | None = None,
    ) -> dict[str, Any]:
        params = {"source_chat_id": source_chat_id, "source_user_id": source_user_id,
                  "target_chat_id": target_chat_id, "text": text, "why": why,
                  "on_request": int(on_request), "status": status, "turn_id": turn_id,
                  "created_at": now_ms()}  # fmt: skip
        return await connection.run_sync(_one, _INSERT, params)

    async def get(self, item_id: int) -> dict[str, Any] | None:
        rows = await self.list(limit=1, item_id=item_id)
        return rows[0] if rows else None

    async def list(
        self,
        *,
        status: str | None = None,
        target_chat_id: int | None = None,
        limit: int = 100,
        item_id: int | None = None,
    ) -> list[dict[str, Any]]:
        """Newest first, with the target and source chat titles."""
        if item_id is not None:
            sql = _LIST.replace("WHERE (", "WHERE o.id = :id AND (")
            params = {"status": None, "chat": None, "limit": 1, "id": item_id}
            return await connection.run_sync(_rows, sql, params)
        params = {"status": status, "chat": target_chat_id, "limit": limit}
        return await connection.run_sync(_rows, _LIST, params)

    async def count_since(self, since: int, target_chat_id: int | None = None) -> int:
        """Pending and sent messages since ``since``, to one chat or all."""
        rows = await connection.run_sync(_rows, _COUNT, {"since": since, "chat": target_chat_id})
        return int(rows[0]["n"])

    async def decide(
        self,
        item_id: int,
        status: str,
        *,
        error: str | None = None,
        tg_message_id: int | None = None,
        text: str | None = None,
    ) -> bool:
        """Move a pending item to ``status``. ``False`` when it was not pending."""
        sql = (
            "UPDATE outbox SET status = ?, error = ?, sent_tg_message_id = ?, decided_at = ?, "
            "text = COALESCE(?, text) WHERE id = ? AND status = 'pending'"
        )
        params = (status, error, tg_message_id, now_ms(), text, item_id)
        return bool(await connection.run_sync(_write, sql, params))

    async def expire(self, before: int) -> int:
        sql = (
            "UPDATE outbox SET status = 'expired', decided_at = ? "
            "WHERE status = 'pending' AND created_at < ?"
        )
        return await connection.run_sync(_write, sql, (now_ms(), before))
