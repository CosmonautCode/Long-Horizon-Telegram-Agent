"""Repository for ``chats``. Chat ids are Telegram ids and may be negative."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from app.foundation.database_service.errors import RecordNotFound
from app.foundation.database_service.functions import connection
from app.foundation.database_service.models.chat import ChatRecord

__all__ = ["ChatFilter", "ChatRepository", "UPDATABLE"]

UPDATABLE = frozenset(
    {
        "mode",
        "paused_until",
        "chat_prompt_id",
        "sampling_version_id",
        "nudge_text",
        "share_profile",
        "notes",
        "unread_count",
        "last_read_at",
        "archived_at",
        "left_at",
        "outreach_direct",
    }
)

_UPSERT = """
INSERT INTO chats (id, type, title, username, first_seen_at) VALUES (?, ?, ?, ?, ?)
ON CONFLICT(id) DO UPDATE SET
  type = excluded.type, title = COALESCE(excluded.title, chats.title),
  username = excluded.username
RETURNING *
"""


class ChatFilter(BaseModel):
    """Chat list filters. ``archived=None`` means both."""

    model_config = ConfigDict(frozen=True)

    q: str | None = None
    type: str | None = None
    mode: str | None = None
    tag_id: int | None = None
    unread: bool = False
    has_prompt: bool = False
    archived: bool | None = False


def _where(f: ChatFilter) -> tuple[str, list]:
    clauses, params = ["1 = 1"], []
    if f.q:
        clauses.append("(title LIKE ? OR username LIKE ? OR CAST(id AS TEXT) LIKE ?)")
        params += [f"%{f.q}%"] * 3
    for column in ("type", "mode"):
        if getattr(f, column):
            clauses.append(f"{column} = ?")
            params.append(getattr(f, column))
    if f.tag_id is not None:
        clauses.append("id IN (SELECT chat_id FROM chat_tags WHERE tag_id = ?)")
        params.append(f.tag_id)
    if f.unread:
        clauses.append("unread_count > 0")
    if f.has_prompt:
        clauses.append("chat_prompt_id IS NOT NULL")
    if f.archived is not None:
        clauses.append("archived_at IS NOT NULL" if f.archived else "archived_at IS NULL")
    return " AND ".join(clauses), params


def _upsert(chat_id, chat_type, title, username, seen_at) -> ChatRecord:
    with connection.write() as conn:
        row = conn.execute(_UPSERT, (chat_id, chat_type, title, username, seen_at)).fetchone()
    return ChatRecord.model_validate(dict(row))


def _get(chat_id: int) -> ChatRecord | None:
    with connection.connect() as conn:
        row = conn.execute("SELECT * FROM chats WHERE id = ?", (chat_id,)).fetchone()
    return ChatRecord.model_validate(dict(row)) if row else None


def _list(f: ChatFilter, limit: int, before: int | None) -> list[ChatRecord]:
    where, params = _where(f)
    sql = (
        f"SELECT * FROM chats WHERE {where} AND (? IS NULL OR last_message_at < ?) "
        "ORDER BY last_message_at DESC NULLS LAST, id DESC LIMIT ?"
    )
    with connection.connect() as conn:
        rows = conn.execute(sql, [*params, before, before, limit]).fetchall()
    return [ChatRecord.model_validate(dict(row)) for row in rows]


def _update(chat_id: int, fields: dict[str, object]) -> ChatRecord:
    unknown = set(fields) - UPDATABLE
    if unknown:
        raise ValueError(f"chat fields cannot be updated: {sorted(unknown)}")
    assignments = ", ".join(f"{name} = :{name}" for name in fields)
    with connection.write() as conn:
        row = conn.execute(
            f"UPDATE chats SET {assignments} WHERE id = :id RETURNING *", {**fields, "id": chat_id}
        ).fetchone()
    if row is None:
        raise RecordNotFound(f"chat {chat_id} not found")
    return ChatRecord.model_validate(dict(row))


def _increment_context_epoch(chat_id: int) -> int:
    with connection.write() as conn:
        row = conn.execute(
            "UPDATE chats SET context_epoch = context_epoch + 1 WHERE id = ? "
            "RETURNING context_epoch",
            (chat_id,),
        ).fetchone()
    if row is None:
        raise RecordNotFound(f"chat {chat_id} not found")
    return int(row["context_epoch"])


def _delete(chat_id: int) -> int:
    with connection.write() as conn:
        # turns and messages reference each other, so break the links before deleting.
        conn.execute(
            "UPDATE messages SET turn_id = NULL, reply_to_message_id = NULL WHERE chat_id = ?",
            (chat_id,),
        )
        conn.execute("DELETE FROM turns WHERE chat_id = ?", (chat_id,))
        cursor = conn.execute("DELETE FROM messages WHERE chat_id = ?", (chat_id,))
        conn.execute(
            "UPDATE chats SET message_count = 0, unread_count = 0, last_message_at = NULL "
            "WHERE id = ?",
            (chat_id,),
        )
    return cursor.rowcount


def _remove(chat_id: int) -> int:
    """Delete the chat and everything in it. Tables that reference the chat cascade."""
    deleted = _delete(chat_id)
    with connection.write() as conn:
        conn.execute("DELETE FROM chats WHERE id = ?", (chat_id,))
    return deleted


class ChatRepository:
    """Async access to chats; stateless."""

    async def upsert(
        self,
        *,
        chat_id: int,
        type: str,
        title: str | None = None,
        username: str | None = None,
        seen_at: int,
    ) -> ChatRecord:
        """Insert a chat or refresh its type/title/username. ``first_seen_at`` is kept."""
        return await connection.run_sync(_upsert, chat_id, type, title, username, seen_at)

    async def get(self, chat_id: int) -> ChatRecord | None:
        return await connection.run_sync(_get, chat_id)

    async def list(
        self,
        *,
        limit: int = 50,
        before_last_message_at: int | None = None,
        filters: ChatFilter | None = None,
    ) -> list[ChatRecord]:
        """Chats by latest activity, newest first. Chats with no messages come last."""
        return await connection.run_sync(
            _list, filters or ChatFilter(), limit, before_last_message_at
        )

    async def update(self, chat_id: int, **fields: object) -> ChatRecord:
        """Set chat control fields. Raises ``ValueError`` for a column not in ``UPDATABLE``."""
        return await connection.run_sync(_update, chat_id, fields)

    async def increment_context_epoch(self, chat_id: int) -> int:
        """Start a new context window. Raises ``RecordNotFound`` for an unknown chat."""
        return await connection.run_sync(_increment_context_epoch, chat_id)

    async def delete_history(self, chat_id: int) -> int:
        """Hard-delete every message and turn of the chat. The chat row stays."""
        return await connection.run_sync(_delete, chat_id)

    async def remove(self, chat_id: int) -> int:
        """Delete the chat row too (prompts, tags, diary, to-do, tool calls cascade)."""
        return await connection.run_sync(_remove, chat_id)
