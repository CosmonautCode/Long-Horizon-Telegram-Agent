"""Repository for relationships, their change history and per-message sentiment."""

from __future__ import annotations

import json
from typing import Any

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.errors import RecordNotFound
from app.foundation.database_service.functions import connection
from app.foundation.database_service.models import RelationshipRecord

__all__ = ["RelationshipRepository"]

_FIELDS = {
    "trust", "sentiment", "level", "messages_since_review", "scored_messages", "locked",
    "enabled", "notes_json", "last_message_at", "last_review_at", "last_decay_at",
    "label", "label_reason", "label_changed_at", "interactions", "feeling", "opinion",
    "private_dms",
}  # fmt: skip
NEW_TRUST, NEW_LEVEL = 30, "stranger"
_LIST = """
SELECT r.*, u.username, u.first_name, u.last_name, u.last_seen_at
FROM relationships r JOIN tg_users u ON u.id = r.user_id
ORDER BY r.trust DESC, r.updated_at DESC LIMIT ?
"""
_RECENT_TEXTS = """
SELECT m.text, m.chat_id, m.sent_at FROM messages m
WHERE m.sender_user_id = ? AND m.direction = 'in' AND m.sent_at > ? AND m.deleted_at IS NULL
ORDER BY m.sent_at DESC LIMIT ?
"""
_EVENT = """
INSERT INTO relationship_events (user_id, chat_id, kind, trust_before, trust_after, level_before,
  level_after, sentiment, reason, signals_json, created_at, feeling_before, feeling_after, opinion)
VALUES (:user_id, :chat_id, :kind, :trust_before, :trust_after, :level_before, :level_after,
  :sentiment, :reason, :signals_json, :created_at, :feeling_before, :feeling_after, :opinion)
"""


def _get(user_id: int) -> RelationshipRecord | None:
    with connection.connect() as conn:
        row = conn.execute("SELECT * FROM relationships WHERE user_id = ?", (user_id,)).fetchone()
    return RelationshipRecord.model_validate(dict(row)) if row else None


def _ensure(user_id: int, now: int) -> RelationshipRecord:
    with connection.write() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO relationships (user_id, trust, level, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, NEW_TRUST, NEW_LEVEL, now, now),
        )
    return _get(user_id)


def _update(user_id: int, fields: dict[str, Any]) -> RelationshipRecord:
    unknown = set(fields) - _FIELDS
    if unknown:
        raise ValueError(f"unknown relationship fields: {sorted(unknown)}")
    sets = ", ".join(f"{key} = :{key}" for key in fields)
    params = {**fields, "user_id": user_id, "updated_at": now_ms()}
    with connection.write() as conn:
        cursor = conn.execute(
            f"UPDATE relationships SET {sets}, updated_at = :updated_at WHERE user_id = :user_id",
            params,
        )
    if cursor.rowcount == 0:
        raise RecordNotFound(f"relationship {user_id}")
    return _get(user_id)


def _write(sql: str, params: tuple | dict) -> None:
    with connection.write() as conn:
        conn.execute(sql, params)


def _rows(sql: str, params: tuple | dict) -> list[dict[str, Any]]:
    with connection.connect() as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]


class RelationshipRepository:
    """Async access to relationships; stateless."""

    async def get(self, user_id: int) -> RelationshipRecord | None:
        return await connection.run_sync(_get, user_id)

    async def ensure(self, user_id: int) -> RelationshipRecord:
        """The relationship with ``user_id``, created with the defaults if there is none."""
        return await connection.run_sync(_ensure, user_id, now_ms())

    async def update(self, user_id: int, **fields: Any) -> RelationshipRecord:
        return await connection.run_sync(_update, user_id, fields)

    async def delete(self, user_id: int) -> None:
        await connection.run_sync(_write, "DELETE FROM relationships WHERE user_id = ?", (user_id,))

    async def list(self, limit: int = 500) -> list[dict[str, Any]]:
        return await connection.run_sync(_rows, _LIST, (limit,))

    async def add_event(self, **event: Any) -> None:
        event.setdefault("chat_id", None)
        event.setdefault("sentiment", None)
        event.setdefault("reason", None)
        event["signals_json"] = json.dumps(event.pop("signals", None) or [])
        event.setdefault("created_at", now_ms())
        for key in ("feeling_before", "feeling_after", "opinion"):
            event.setdefault(key, None)
        await connection.run_sync(_write, _EVENT, event)

    async def events(
        self, *, user_id: int | None = None, since: int = 0, limit: int = 200
    ) -> list[dict[str, Any]]:
        sql = (
            "SELECT * FROM relationship_events WHERE (? IS NULL OR user_id = ?) "
            "AND created_at >= ? ORDER BY id DESC LIMIT ?"
        )
        return await connection.run_sync(_rows, sql, (user_id, user_id, since, limit))

    async def add_sentiment(self, message_id: int, user_id: int, score: float, label: str) -> None:
        sql = (
            "INSERT OR REPLACE INTO message_sentiment (message_id, user_id, score, label, "
            "created_at) VALUES (?, ?, ?, ?, ?)"
        )
        await connection.run_sync(_write, sql, (message_id, user_id, score, label, now_ms()))

    async def sentiment_since(self, user_id: int, since: int) -> list[dict[str, Any]]:
        sql = (
            "SELECT score, label, created_at FROM message_sentiment "
            "WHERE user_id = ? AND created_at >= ? ORDER BY created_at"
        )
        return await connection.run_sync(_rows, sql, (user_id, since))

    async def recent_texts(self, user_id: int, since: int, limit: int) -> list[dict[str, Any]]:
        """The person's own messages after ``since``, oldest first."""
        rows = await connection.run_sync(_rows, _RECENT_TEXTS, (user_id, since, limit))
        return list(reversed(rows))

    async def stale(self, silent_before: int, decayed_before: int) -> list[RelationshipRecord]:
        """Unlocked relationships silent since ``silent_before``, not decayed recently."""
        sql = (
            "SELECT * FROM relationships WHERE locked = 0 AND enabled = 1 "
            "AND COALESCE(last_message_at, created_at) < ? "
            "AND COALESCE(last_decay_at, 0) < ?"
        )
        rows = await connection.run_sync(_rows, sql, (silent_before, decayed_before))
        return [RelationshipRecord.model_validate(row) for row in rows]
