"""One-time copy of the first attempt's ``admin.db`` (chats + messages) into ``hyena.db``.

``role=user`` becomes ``in/user/received`` and ``role=assistant`` becomes
``out/bot/sent``. Imported rows get context epoch 0. The source file is read
only. Running the import twice adds nothing: rows already present are skipped.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.errors import DatabaseError
from app.foundation.database_service.functions import connection

__all__ = ["ImportCounts", "import_admin_db", "to_epoch_ms"]

ImportCounts = dict[str, int]

_ROLE_MAP = {"user": ("in", "user", "received"), "assistant": ("out", "bot", "sent")}


def to_epoch_ms(value: str | None) -> int | None:
    """Parse ISO-8601 or SQLite ``YYYY-MM-DD HH:MM:SS`` (UTC) into epoch milliseconds."""
    if not value:
        return None
    parsed = datetime.fromisoformat(value.replace(" ", "T"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return int(parsed.timestamp() * 1000)


def _read(source: Path) -> tuple[list[sqlite3.Row], list[sqlite3.Row]]:
    uri = f"file:{source.as_posix()}?mode=ro"
    try:
        with closing(sqlite3.connect(uri, uri=True)) as conn:
            conn.row_factory = sqlite3.Row
            chats = conn.execute("SELECT * FROM chats").fetchall()
            messages = conn.execute("SELECT * FROM messages ORDER BY id").fetchall()
    except sqlite3.Error as err:
        raise DatabaseError(f"cannot read legacy database {source}: {err}") from err
    return chats, messages


def import_admin_db(source: Path) -> ImportCounts:
    chats, messages = _read(Path(source))
    counts = {"chats": 0, "messages": 0, "skipped": 0}
    recorded_at = now_ms()
    with connection.write() as conn:
        for chat in chats:
            seen = to_epoch_ms(chat["created_at"]) or recorded_at
            cursor = conn.execute(
                "INSERT OR IGNORE INTO chats (id, type, title, first_seen_at) VALUES (?, ?, ?, ?)",
                (chat["id"], chat["chat_type"], chat["title"], seen),
            )
            counts["chats"] += cursor.rowcount
        for message in messages:
            mapped = _ROLE_MAP.get(message["role"])
            sent_at = to_epoch_ms(message["created_at"]) or recorded_at
            exists = conn.execute(
                "SELECT 1 FROM messages WHERE chat_id = ? AND sent_at = ? AND text = ?",
                (message["chat_id"], sent_at, message["content"]),
            ).fetchone()
            if mapped is None or exists:
                counts["skipped"] += 1
                continue
            direction, origin, status = mapped
            conn.execute(
                "INSERT INTO messages (chat_id, direction, origin, text, status, context_epoch, "
                "sent_at, recorded_at) VALUES (?, ?, ?, ?, ?, 0, ?, ?)",
                (
                    message["chat_id"],
                    direction,
                    origin,
                    message["content"],
                    status,
                    sent_at,
                    recorded_at,
                ),
            )
            conn.execute(
                "UPDATE chats SET message_count = message_count + 1, "
                "last_message_at = MAX(COALESCE(last_message_at, 0), ?) WHERE id = ?",
                (sent_at, message["chat_id"]),
            )
            counts["messages"] += 1
    return counts
