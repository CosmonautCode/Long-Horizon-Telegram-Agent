"""Read queries across relationships, people and chats: who Yeena knows, and where from."""

from __future__ import annotations

from typing import Any

from app.foundation.database_service.functions import connection

__all__ = ["RelationshipQueryRepository"]

_KNOWN = """
SELECT r.user_id, r.trust, r.level, r.feeling, r.opinion, r.label, r.interactions,
       r.sentiment, r.private_dms, r.last_message_at, u.username, u.first_name, u.last_name,
       u.access
FROM relationships r JOIN tg_users u ON u.id = r.user_id
WHERE r.enabled = 1
"""
_CHATS = """
SELECT DISTINCT m.sender_user_id AS user_id, c.id AS chat_id, c.type, c.title
FROM messages m JOIN chats c ON c.id = m.chat_id
WHERE m.sender_user_id IN ({ids})
"""
_IN_CHAT = (
    "SELECT DISTINCT sender_user_id FROM messages WHERE chat_id = ? AND sender_user_id IS NOT NULL"
)


def _rows(sql: str, params: tuple) -> list[dict[str, Any]]:
    with connection.connect() as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]


def _known() -> list[dict[str, Any]]:
    people = _rows(_KNOWN, ())
    if not people:
        return []
    ids = [p["user_id"] for p in people]
    chats: dict[int, list[dict[str, Any]]] = {}
    for row in _rows(_CHATS.format(ids=",".join("?" * len(ids))), tuple(ids)):
        chats.setdefault(row["user_id"], []).append(row)
    for person in people:
        person["chats"] = chats.get(person["user_id"], [])
    return people


class RelationshipQueryRepository:
    """Async read queries; stateless."""

    async def known(self) -> list[dict[str, Any]]:
        """Everyone with a tracked relationship, with their names and the chats they post in."""
        return await connection.run_sync(_known)

    async def posters_in(self, chat_id: int) -> set[int]:
        rows = await connection.run_sync(_rows, _IN_CHAT, (chat_id,))
        return {row["sender_user_id"] for row in rows}
