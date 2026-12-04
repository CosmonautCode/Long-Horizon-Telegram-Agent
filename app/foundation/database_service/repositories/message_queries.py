"""Read-side message queries: full-text search and messages waiting for an operator turn."""

from __future__ import annotations

from typing import Any

from app.foundation.database_service.functions import connection
from app.foundation.database_service.models.message import MessageRecord

__all__ = ["MessageQueryRepository", "PENDING_REASONS"]

PENDING_REASONS = ("manual", "paused", "cancelled", "bot_paused")

_SEARCH = """
SELECT m.*, c.title AS chat_title,
       snippet(messages_fts, 0, '[[', ']]', ' … ', 12) AS snippet
FROM messages_fts
JOIN messages m ON m.id = messages_fts.rowid
JOIN chats c ON c.id = m.chat_id
WHERE messages_fts MATCH ?
  AND (? IS NULL OR m.chat_id = ?)
  AND (? IS NULL OR m.origin = ?)
  AND (? IS NULL OR m.sent_at >= ?)
  AND (? IS NULL OR m.sent_at < ?)
ORDER BY m.id DESC LIMIT ?
"""


def _fts_query(text: str) -> str:
    """Quote every word, so user input is never parsed as FTS5 syntax."""
    words = [w.replace('"', '""') for w in text.split() if w.strip()]
    return " ".join(f'"{word}"' for word in words)


def _search(
    text: str,
    chat_id: int | None,
    origin: str | None,
    since: int | None,
    until: int | None,
    limit: int,
) -> list[dict[str, Any]]:
    query = _fts_query(text)
    if not query:
        return []
    params = (query, chat_id, chat_id, origin, origin, since, since, until, until, limit)
    with connection.connect() as conn:
        return [dict(row) for row in conn.execute(_SEARCH, params).fetchall()]


def _pending(chat_id: int, epoch: int) -> list[MessageRecord]:
    marks = ", ".join("?" for _ in PENDING_REASONS)
    with connection.connect() as conn:
        rows = conn.execute(
            f"SELECT * FROM messages WHERE chat_id = ? AND context_epoch = ? AND direction = 'in' "
            f"AND turn_id IS NULL AND status = 'ignored' AND ignore_reason IN ({marks}) "
            "ORDER BY id",
            (chat_id, epoch, *PENDING_REASONS),
        ).fetchall()
    return [MessageRecord.model_validate(dict(row)) for row in rows]


def _attach(message_ids: list[int], turn_id: int) -> None:
    with connection.write() as conn:
        conn.executemany(
            "UPDATE messages SET turn_id = ? WHERE id = ?", [(turn_id, i) for i in message_ids]
        )


def _by_telegram_id(chat_id: int, tg_message_id: int) -> MessageRecord | None:
    with connection.connect() as conn:
        row = conn.execute(
            "SELECT * FROM messages WHERE chat_id = ? AND tg_message_id = ?",
            (chat_id, tg_message_id),
        ).fetchone()
    return MessageRecord.model_validate(dict(row)) if row else None


def _latest_inbound(chat_id: int) -> MessageRecord | None:
    with connection.connect() as conn:
        row = conn.execute(
            "SELECT * FROM messages WHERE chat_id = ? AND direction = 'in' "
            "ORDER BY id DESC LIMIT 1",
            (chat_id,),
        ).fetchone()
    return MessageRecord.model_validate(dict(row)) if row else None


class MessageQueryRepository:
    """Async read-side message queries; stateless."""

    async def search(
        self,
        text: str,
        *,
        chat_id: int | None = None,
        origin: str | None = None,
        since: int | None = None,
        until: int | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """Full-text search, newest first. ``snippet`` marks hits with ``[[`` and ``]]``."""
        return await connection.run_sync(_search, text, chat_id, origin, since, until, limit)

    async def pending_for_operator(
        self, chat_id: int, *, context_epoch: int
    ) -> list[MessageRecord]:
        """User messages the bot did not answer (manual, paused, cancelled), oldest first."""
        return await connection.run_sync(_pending, chat_id, context_epoch)

    async def attach_to_turn(self, message_ids: list[int], turn_id: int) -> None:
        if message_ids:
            await connection.run_sync(_attach, message_ids, turn_id)

    async def by_telegram_id(self, chat_id: int, tg_message_id: int) -> MessageRecord | None:
        """The stored message for a Telegram message id in a chat."""
        return await connection.run_sync(_by_telegram_id, chat_id, tg_message_id)

    async def latest_inbound(self, chat_id: int) -> MessageRecord | None:
        return await connection.run_sync(_latest_inbound, chat_id)
