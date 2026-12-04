"""Repository for ``tg_users``."""

from __future__ import annotations

from app.foundation.database_service.errors import RecordNotFound
from app.foundation.database_service.functions import connection
from app.foundation.database_service.models.user import UserProfile, UserRecord

__all__ = ["UserRepository"]

_UPSERT = """
INSERT INTO tg_users
  (id, username, first_name, last_name, language_code, is_bot, first_seen_at, last_seen_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(id) DO UPDATE SET
  username = excluded.username, first_name = excluded.first_name,
  last_name = excluded.last_name, language_code = excluded.language_code,
  is_bot = excluded.is_bot, last_seen_at = MAX(last_seen_at, excluded.last_seen_at)
RETURNING *
"""


def _upsert(user: UserProfile, seen_at: int) -> UserRecord:
    params = (
        user.id,
        user.username,
        user.first_name,
        user.last_name,
        user.language_code,
        int(user.is_bot),
        seen_at,
        seen_at,
    )
    with connection.write() as conn:
        row = conn.execute(_UPSERT, params).fetchone()
    return UserRecord.model_validate(dict(row))


def _get(user_id: int) -> UserRecord | None:
    with connection.connect() as conn:
        row = conn.execute("SELECT * FROM tg_users WHERE id = ?", (user_id,)).fetchone()
    return UserRecord.model_validate(dict(row)) if row else None


def _set_bio(user_id: int, bio: str | None, fetched_at: int) -> UserRecord:
    with connection.write() as conn:
        row = conn.execute(
            "UPDATE tg_users SET bio = ?, bio_fetched_at = ? WHERE id = ? RETURNING *",
            (bio, fetched_at, user_id),
        ).fetchone()
    if row is None:
        raise RecordNotFound(f"user {user_id} not found")
    return UserRecord.model_validate(dict(row))


_LIST = """
SELECT u.*,
  (SELECT COUNT(*) FROM messages m WHERE m.sender_user_id = u.id) AS messages,
  (SELECT COUNT(DISTINCT m.chat_id) FROM messages m WHERE m.sender_user_id = u.id) AS chats,
  (SELECT COUNT(*) FROM turns t JOIN messages m ON m.id = t.trigger_message_id
     WHERE m.sender_user_id = u.id) AS turns,
  (SELECT COALESCE(SUM(f.score), 0) FROM feedback f JOIN turns t ON t.id = (
     SELECT turn_id FROM messages WHERE id = f.message_id)
   JOIN messages m ON m.id = t.trigger_message_id WHERE m.sender_user_id = u.id) AS feedback
FROM tg_users u
WHERE (? IS NULL OR u.username LIKE ? OR u.first_name LIKE ? OR u.last_name LIKE ?
       OR CAST(u.id AS TEXT) = ?)
  AND (? IS NULL OR u.access = ?)
ORDER BY u.last_seen_at DESC LIMIT ?
"""


def _list(q: str | None, access: str | None, limit: int) -> list[dict]:
    like = f"%{q}%" if q else None
    params = (q, like, like, like, q, access, access, limit)
    with connection.connect() as conn:
        return [dict(row) for row in conn.execute(_LIST, params).fetchall()]


def _set(user_id: int, fields: dict[str, object]) -> UserRecord:
    assignments = ", ".join(f"{name} = :{name}" for name in fields)
    with connection.write() as conn:
        row = conn.execute(
            f"UPDATE tg_users SET {assignments} WHERE id = :id RETURNING *",
            {**fields, "id": user_id},
        ).fetchone()
    if row is None:
        raise RecordNotFound(f"user {user_id} not found")
    return UserRecord.model_validate(dict(row))


_OWN = "SELECT id FROM messages WHERE sender_user_id = :user"
_TRIGGERED = f"SELECT id FROM turns WHERE trigger_message_id IN ({_OWN})"


def _delete_data(user_id: int) -> dict[str, int]:
    """The user's messages, the turns they triggered, the bot replies of those turns, and the
    relationship with them."""
    params = {"user": user_id}
    with connection.write() as conn:
        replies = conn.execute(
            f"DELETE FROM messages WHERE direction = 'out' AND turn_id IN ({_TRIGGERED})", params
        ).rowcount
        conn.execute(f"UPDATE messages SET turn_id = NULL WHERE turn_id IN ({_TRIGGERED})", params)
        conn.execute(
            f"UPDATE messages SET reply_to_message_id = NULL WHERE reply_to_message_id IN ({_OWN})",
            params,
        )
        turns = conn.execute(f"DELETE FROM turns WHERE id IN ({_TRIGGERED})", params).rowcount
        messages = conn.execute(
            "DELETE FROM messages WHERE sender_user_id = :user", params
        ).rowcount
        conn.execute(
            "UPDATE tg_users SET bio = NULL, bio_fetched_at = NULL, notes = NULL WHERE id = :user",
            params,
        )
        conn.execute("DELETE FROM relationship_events WHERE user_id = :user", params)
        conn.execute("DELETE FROM relationships WHERE user_id = :user", params)
        conn.execute("DELETE FROM person_aliases WHERE user_id = :user", params)
        conn.execute("DELETE FROM person_links WHERE user_a = :user OR user_b = :user", params)
    return {"messages": messages, "replies": replies, "turns": turns}


def _write_count(sql: str, params: tuple) -> int:
    with connection.write() as conn:
        return conn.execute(sql, params).rowcount


class UserRepository:
    """Async access to Telegram users; stateless."""

    async def upsert(self, user: UserProfile, *, seen_at: int) -> UserRecord:
        """Insert a user or refresh the profile. Keeps ``first_seen_at`` and the bio."""
        return await connection.run_sync(_upsert, user, seen_at)

    async def get(self, user_id: int) -> UserRecord | None:
        return await connection.run_sync(_get, user_id)

    async def set_bio(self, user_id: int, bio: str | None, fetched_at: int) -> UserRecord:
        """Store a fetched bio. Raises ``RecordNotFound`` for an unknown user."""
        return await connection.run_sync(_set_bio, user_id, bio, fetched_at)

    async def list(
        self, *, q: str | None = None, access: str | None = None, limit: int = 200
    ) -> list[dict]:
        """Users with message, chat, turn and feedback counts, most recently seen first."""
        return await connection.run_sync(_list, q, access, limit)

    async def set_access(self, user_id: int, access: str) -> UserRecord:
        if access not in {"default", "allowed", "blocked"}:
            raise ValueError(f"unknown access level: {access}")
        return await connection.run_sync(_set, user_id, {"access": access})

    async def set_notes(self, user_id: int, notes: str | None) -> UserRecord:
        return await connection.run_sync(_set, user_id, {"notes": notes})

    async def delete_data(self, user_id: int) -> dict[str, int]:
        """Delete the user's messages and the turns they triggered (privacy request)."""
        return await connection.run_sync(_delete_data, user_id)

    async def set_timezone(self, user_id: int, timezone: str | None) -> bool:
        """An IANA zone like ``Europe/London`` for this person, or ``None`` to clear it."""
        sql = "UPDATE tg_users SET timezone = ? WHERE id = ?"
        return bool(await connection.run_sync(_write_count, sql, (timezone, user_id)))

    async def set_no_outreach(self, user_id: int, on: bool) -> UserRecord:
        """``True``: Yeena never messages them first from another chat."""
        return await connection.run_sync(_set, user_id, {"no_outreach": int(on)})
