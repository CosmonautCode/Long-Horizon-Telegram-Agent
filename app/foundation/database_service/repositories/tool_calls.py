"""Repository for ``tool_calls``: every tool call the model made in a reply."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from app.foundation.database_service.functions import connection
from app.foundation.database_service.models import ToolCallRecord

__all__ = ["ToolCallRepository"]

_INSERT = """
INSERT INTO tool_calls (
  turn_id, chat_id, tool_call_id, tool_name, args_json, result_text, outcome, called_at
) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
"""
_FOR_TURN = "SELECT * FROM tool_calls WHERE turn_id = ? ORDER BY id"
# Playground and insight runs are tests, not real use.
_REAL = "t.source NOT IN ('playground', 'insight')"
_ROWS = f"""
SELECT tc.tool_name, tc.outcome, tc.called_at, tc.chat_id
FROM tool_calls tc JOIN turns t ON t.id = tc.turn_id
WHERE tc.called_at >= ? AND tc.called_at < ? AND {_REAL}
ORDER BY tc.called_at
"""
_RECENT = f"""
SELECT tc.id, tc.turn_id, tc.chat_id, c.title AS chat_title, tc.tool_name,
       tc.args_json, SUBSTR(tc.result_text, 1, 300) AS result_text, tc.outcome, tc.called_at
FROM tool_calls tc JOIN turns t ON t.id = tc.turn_id JOIN chats c ON c.id = tc.chat_id
WHERE (? IS NULL OR tc.tool_name = ?) AND {_REAL}
ORDER BY tc.id DESC LIMIT ?
"""
_TURNS_WITH_TOOLS = f"""
SELECT COUNT(DISTINCT tc.turn_id) AS with_tools,
       (SELECT COUNT(*) FROM turns t WHERE t.status = 'succeeded' AND {_REAL}
          AND t.finished_at >= :since AND t.finished_at < :until) AS replies
FROM tool_calls tc JOIN turns t ON t.id = tc.turn_id
WHERE tc.called_at >= :since AND tc.called_at < :until AND {_REAL}
"""


def _add(turn_id: int, chat_id: int, calls: Sequence[ToolCallRecord], at: int) -> None:
    rows = [
        (turn_id, chat_id, c.tool_call_id, c.tool_name, c.args_json, c.result_text, c.outcome, at)
        for c in calls
    ]
    with connection.write() as conn:
        conn.executemany(_INSERT, rows)


def _rows(sql: str, params: tuple | dict) -> list[dict[str, Any]]:
    with connection.connect() as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]


class ToolCallRepository:
    """Async access to stored tool calls; stateless."""

    async def add(
        self, turn_id: int, chat_id: int, calls: Sequence[ToolCallRecord], *, called_at: int
    ) -> None:
        if calls:
            await connection.run_sync(_add, turn_id, chat_id, calls, called_at)

    async def for_turn(self, turn_id: int) -> list[dict[str, Any]]:
        return await connection.run_sync(_rows, _FOR_TURN, (turn_id,))

    async def rows(self, since: int, until: int) -> list[dict[str, Any]]:
        """Name, outcome, time and chat of each real call in the window, oldest first."""
        return await connection.run_sync(_rows, _ROWS, (since, until))

    async def recent(
        self, *, tool_name: str | None = None, limit: int = 50
    ) -> list[dict[str, Any]]:
        return await connection.run_sync(_rows, _RECENT, (tool_name, tool_name, limit))

    async def reply_share(self, since: int, until: int) -> dict[str, int]:
        """How many replies in the window called a tool, out of all succeeded replies."""
        found = await connection.run_sync(
            _rows, _TURNS_WITH_TOOLS, {"since": since, "until": until}
        )
        return {"with_tools": found[0]["with_tools"], "replies": found[0]["replies"]}
