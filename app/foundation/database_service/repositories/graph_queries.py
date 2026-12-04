"""Read queries for the knowledge graph: who talks with whom, and who shares which groups.

"Talks with" counts back-and-forth in groups: a message from one person followed within five
minutes by a message from another person in the same group. Telegram reply links are not
stored for inbound messages, so this is the observed signal.
"""

from __future__ import annotations

from typing import Any

from app.foundation.database_service.functions import connection

__all__ = ["GraphQueryRepository"]

_EXCHANGES = """
WITH ordered AS (
  SELECT m.chat_id, m.sender_user_id AS who, m.sent_at,
         LAG(m.sender_user_id) OVER (PARTITION BY m.chat_id ORDER BY m.sent_at, m.id) AS prev,
         LAG(m.sent_at) OVER (PARTITION BY m.chat_id ORDER BY m.sent_at, m.id) AS prev_at
  FROM messages m JOIN chats c ON c.id = m.chat_id
  WHERE c.type != 'private' AND m.direction = 'in' AND m.origin = 'user'
    AND m.sender_user_id IS NOT NULL AND m.sent_at BETWEEN :since AND :until
)
SELECT MIN(who, prev) AS a, MAX(who, prev) AS b, COUNT(*) AS n
FROM ordered
WHERE prev IS NOT NULL AND prev != who AND sent_at - prev_at <= 300000
GROUP BY MIN(who, prev), MAX(who, prev)
"""
_SHARED = """
WITH posters AS (
  SELECT DISTINCT m.chat_id, m.sender_user_id AS who
  FROM messages m JOIN chats c ON c.id = m.chat_id
  WHERE c.type != 'private' AND m.direction = 'in' AND m.sender_user_id IS NOT NULL
)
SELECT x.who AS a, y.who AS b, COUNT(*) AS n
FROM posters x JOIN posters y ON x.chat_id = y.chat_id AND x.who < y.who
GROUP BY x.who, y.who
"""


def _rows(sql: str, params: dict | tuple = ()) -> list[dict[str, Any]]:
    with connection.connect() as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]


class GraphQueryRepository:
    """Async read queries for the graph; stateless."""

    async def exchanges(self, since: int, until: int) -> list[dict[str, Any]]:
        """``[{a, b, n}]``: back-and-forth between two people in groups in the window."""
        return await connection.run_sync(_rows, _EXCHANGES, {"since": since, "until": until})

    async def shared_groups(self) -> list[dict[str, Any]]:
        """``[{a, b, n}]``: groups where both people have posted."""
        return await connection.run_sync(_rows, _SHARED)
