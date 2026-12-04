"""Read-only lookups of the people in a chat, for tools and memory tagging."""

from __future__ import annotations

from typing import Any

from app.foundation.database_service.functions import connection

__all__ = ["ChatPeopleRepository"]

_IN_CHAT = """
SELECT u.id, u.username, u.first_name, u.last_name, u.first_seen_at, u.last_seen_at,
       COUNT(m.id) AS messages, MIN(m.sent_at) AS first_message_at,
       MAX(m.sent_at) AS last_message_at
FROM tg_users u JOIN messages m ON m.sender_user_id = u.id AND m.chat_id = ?
WHERE u.is_bot = 0
GROUP BY u.id
ORDER BY messages DESC
"""
_RECENT = """
SELECT m.sent_at, m.text, m.direction, m.origin, m.sender_user_id,
       COALESCE(u.first_name, u.username, 'someone') AS who
FROM messages m LEFT JOIN tg_users u ON u.id = m.sender_user_id
WHERE m.chat_id = ? AND m.sent_at >= ? AND m.deleted_at IS NULL
ORDER BY m.sent_at DESC LIMIT ?
"""
_NAMES = "SELECT id, username, first_name, last_name FROM tg_users WHERE is_bot = 0"
_KNOWN_PEOPLE = """
SELECT u.id, u.username, u.first_name, u.last_name, u.first_seen_at, u.last_seen_at,
       (SELECT COUNT(*) FROM messages m WHERE m.sender_user_id = u.id) AS messages,
       (SELECT MAX(sent_at) FROM messages m WHERE m.sender_user_id = u.id) AS last_message_at
FROM tg_users u WHERE u.is_bot = 0
"""
_ALIAS = "SELECT DISTINCT user_id FROM person_aliases WHERE alias = ? COLLATE NOCASE"


def _rows(sql: str, params: tuple) -> list[dict[str, Any]]:
    with connection.connect() as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]


def matches(person: dict[str, Any], name: str) -> bool:
    """``name`` is the person's @username, first name, or full name (case ignored)."""
    wanted = name.strip().lstrip("@").casefold()
    full = " ".join(p for p in (person.get("first_name"), person.get("last_name")) if p)
    names = {person.get("username"), person.get("first_name"), full}
    return bool(wanted) and wanted in {n.casefold() for n in names if n}


class ChatPeopleRepository:
    """Async reads of who is in a chat; stateless."""

    async def in_chat(self, chat_id: int) -> list[dict[str, Any]]:
        """People who have posted in the chat, most active first."""
        return await connection.run_sync(_rows, _IN_CHAT, (chat_id,))

    async def find_in_chat(self, chat_id: int, name: str) -> dict[str, Any] | None:
        """The one person in the chat with this name, or ``None`` (none, or more than one)."""
        found = [p for p in await self.in_chat(chat_id) if matches(p, name)]
        return found[0] if len(found) == 1 else None

    async def recent_messages(self, chat_id: int, since: int, limit: int) -> list[dict[str, Any]]:
        """Messages in the chat since ``since``, oldest first."""
        rows = await connection.run_sync(_rows, _RECENT, (chat_id, since, limit))
        return list(reversed(rows))

    async def find_known(self, name: str) -> dict[str, Any] | None:
        """Anyone Yeena has met, by alias, @username, first name or full name. ``None`` when
        nobody or more than one person matches."""
        people = await connection.run_sync(_rows, _KNOWN_PEOPLE, ())
        by_alias = await connection.run_sync(_rows, _ALIAS, (name.strip().lstrip("@"),))
        ids = {row["user_id"] for row in by_alias}
        found = [p for p in people if p["id"] in ids] or [p for p in people if matches(p, name)]
        return found[0] if len(found) == 1 else None

    async def names(self) -> list[dict[str, Any]]:
        """Every person's id and names, for matching names in old memories."""
        return await connection.run_sync(_rows, _NAMES, ())
