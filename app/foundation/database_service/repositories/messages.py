"""Repository for ``messages``.

An insert and the chat activity update (``last_message_at``, ``message_count``)
commit in ONE transaction, so the counters never drift from the rows.
"""

from __future__ import annotations

import sqlite3

from pydantic import BaseModel, ConfigDict

from app.foundation.database_service.errors import DatabaseError, RecordNotFound
from app.foundation.database_service.functions import connection
from app.foundation.database_service.models.message import Direction, MessageRecord, Origin

__all__ = ["MessageRepository", "NewMessage"]

_INSERT = """
INSERT INTO messages (
  chat_id, tg_message_id, tg_update_id, sender_user_id, direction, origin, text, model_text,
  reply_to_message_id, status, ignore_reason, context_epoch, turn_id, sent_at, recorded_at
) VALUES (
  :chat_id, :tg_message_id, :tg_update_id, :sender_user_id, :direction, :origin, :text,
  :model_text, :reply_to_message_id, :status, :ignore_reason,
  (SELECT context_epoch FROM chats WHERE id = :chat_id), :turn_id, :sent_at, :recorded_at
)
RETURNING *
"""
_TOUCH_CHAT = """
UPDATE chats SET message_count = message_count + 1,
  last_message_at = MAX(COALESCE(last_message_at, 0), :sent_at),
  unread_count = unread_count + (CASE WHEN :direction = 'in' THEN 1 ELSE 0 END)
WHERE id = :chat_id
"""
_PAGE = """
SELECT * FROM messages
WHERE chat_id = ? AND (? IS NULL OR id < ?) AND (? IS NULL OR id > ?)
ORDER BY id DESC LIMIT ?
"""


class NewMessage(BaseModel):
    """Fields for a message insert. ``context_epoch`` is copied from the chat."""

    model_config = ConfigDict(frozen=True)

    chat_id: int
    direction: Direction
    origin: Origin
    text: str
    status: str
    sent_at: int
    recorded_at: int
    tg_message_id: int | None = None
    tg_update_id: int | None = None
    sender_user_id: int | None = None
    model_text: str | None = None
    reply_to_message_id: int | None = None
    ignore_reason: str | None = None
    turn_id: int | None = None


def _insert(message: NewMessage) -> MessageRecord | None:
    params = message.model_dump()
    try:
        with connection.write() as conn:
            row = conn.execute(_INSERT, params).fetchone()
            conn.execute(_TOUCH_CHAT, params)
    except DatabaseError as err:
        if isinstance(err.__cause__, sqlite3.IntegrityError) and _is_duplicate(message):
            return None
        raise
    return MessageRecord.model_validate(dict(row))


def _is_duplicate(message: NewMessage) -> bool:
    if message.tg_update_id is None and message.tg_message_id is None:
        return False
    with connection.connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM messages WHERE tg_update_id = ? OR (chat_id = ? AND tg_message_id = ?)",
            (message.tg_update_id, message.chat_id, message.tg_message_id),
        ).fetchone()
    return row is not None


def _update(message_id: int, fields: dict[str, object]) -> MessageRecord:
    assignments = ", ".join(f"{name} = :{name}" for name in fields)
    with connection.write() as conn:
        row = conn.execute(
            f"UPDATE messages SET {assignments} WHERE id = :id RETURNING *",
            {**fields, "id": message_id},
        ).fetchone()
    if row is None:
        raise RecordNotFound(f"message {message_id} not found")
    return MessageRecord.model_validate(dict(row))


def _get(message_id: int) -> MessageRecord | None:
    with connection.connect() as conn:
        row = conn.execute("SELECT * FROM messages WHERE id = ?", (message_id,)).fetchone()
    return MessageRecord.model_validate(dict(row)) if row else None


def _page(
    chat_id: int, before_id: int | None, after_id: int | None, limit: int
) -> list[MessageRecord]:
    params = (chat_id, before_id, before_id, after_id, after_id, limit)
    with connection.connect() as conn:
        rows = conn.execute(_PAGE, params).fetchall()
    return [MessageRecord.model_validate(dict(row)) for row in rows]


class MessageRepository:
    """Async access to messages; stateless."""

    async def insert(self, message: NewMessage) -> MessageRecord | None:
        """Store a message and touch the chat. Returns ``None`` for a re-delivered update."""
        return await connection.run_sync(_insert, message)

    async def update_status(
        self,
        message_id: int,
        *,
        status: str,
        ignore_reason: str | None = None,
        turn_id: int | None = None,
    ) -> MessageRecord:
        fields: dict[str, object] = {"status": status, "ignore_reason": ignore_reason}
        if turn_id is not None:
            fields["turn_id"] = turn_id
        return await connection.run_sync(_update, message_id, fields)

    async def set_tg_message_id(self, message_id: int, tg_message_id: int) -> MessageRecord:
        return await connection.run_sync(_update, message_id, {"tg_message_id": tg_message_id})

    async def get(self, message_id: int) -> MessageRecord | None:
        return await connection.run_sync(_get, message_id)

    async def page(
        self,
        chat_id: int,
        *,
        before_id: int | None = None,
        after_id: int | None = None,
        limit: int = 50,
    ) -> list[MessageRecord]:
        """Newest first. Pass the smallest id of the last page as ``before_id``."""
        return await connection.run_sync(_page, chat_id, before_id, after_id, limit)

    async def update_text(self, message_id: int, *, text: str, edited_at: int) -> MessageRecord:
        fields = {"text": text, "edited_at": edited_at}
        return await connection.run_sync(_update, message_id, fields)

    async def mark_deleted(self, message_id: int, *, deleted_at: int) -> MessageRecord:
        return await connection.run_sync(_update, message_id, {"deleted_at": deleted_at})
