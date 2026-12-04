"""The turn inspector: everything about one reply, for "why did the bot say that?"."""

from __future__ import annotations

import json
from typing import Any

from app.messaging.chat_service.errors import TurnNotFound
from app.messaging.chat_service.models.deps import ChatDeps

__all__ = ["flatten_history", "turn_detail"]


def flatten_history(history_json: str | None) -> list[dict[str, Any]]:
    """Stored pydantic-ai messages as simple ``{role, kind, text}`` rows for display."""
    if not history_json:
        return []
    rows: list[dict[str, Any]] = []
    for message in json.loads(history_json):
        role = "user" if message.get("kind") == "request" else "assistant"
        for part in message.get("parts", []):
            kind = part.get("part_kind", "unknown")
            if kind in ("tool-call", "tool-return"):
                text = json.dumps(
                    {
                        "tool": part.get("tool_name"),
                        "args": part.get("args"),
                        "result": part.get("content"),
                    },
                    default=str,
                )
            else:
                content = part.get("content")
                text = content if isinstance(content, str) else json.dumps(content, default=str)
            rows.append({"role": role, "kind": kind, "text": text})
    return rows


async def turn_detail(deps: ChatDeps, turn_id: int) -> dict[str, Any]:
    turn = await deps.turns.get(turn_id)
    if turn is None:
        raise TurnNotFound(turn_id)
    trigger = await deps.messages.get(turn.trigger_message_id) if turn.trigger_message_id else None
    replies = [
        m.model_dump()
        for m in await deps.messages.page(turn.chat_id, after_id=turn.trigger_message_id, limit=20)
        if m.turn_id == turn.id and m.direction == "out"
    ]
    timing = {
        "queue_ms": (turn.started_at - turn.queued_at) if turn.started_at else None,
        "first_token_ms": turn.first_token_ms,
        "total_ms": (turn.finished_at - turn.queued_at) if turn.finished_at else None,
    }
    return {
        "turn": turn.model_dump(exclude={"history_json", "settings_json"}),
        "settings": json.loads(turn.settings_json or "{}"),
        "trigger": trigger.model_dump() if trigger else None,
        "replies": replies,
        "timing": timing,
        "new_messages": flatten_history(turn.history_json),
        "tool_calls": await deps.tool_calls.for_turn(turn.id),
    }
