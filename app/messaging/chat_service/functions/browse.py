"""Read chats for the console: filtered list, detail with statistics, message pages."""

from __future__ import annotations

from typing import Any

from app.foundation.common_service.clock import now_ms
from app.foundation.common_service.mathstats import percentile, ratio
from app.foundation.database_service.models import ChatRecord
from app.foundation.database_service.repositories import ChatFilter
from app.messaging.chat_service.models.deps import ChatDeps
from app.messaging.conversation_service.errors import ChatNotFound

__all__ = ["chat_detail", "get_chat", "list_chats", "mark_read", "page_messages"]


async def get_chat(deps: ChatDeps, chat_id: int) -> ChatRecord:
    chat = await deps.chats.get(chat_id)
    if chat is None:
        raise ChatNotFound(chat_id)
    return chat


async def list_chats(
    deps: ChatDeps, filters: ChatFilter, *, limit: int, before: int | None
) -> list[dict[str, Any]]:
    chats = await deps.chats.list(limit=limit, before_last_message_at=before, filters=filters)
    tags = await deps.annotations.chat_tags()
    active = {turn.chat_id for turn in await deps.turns.active()}
    return [
        {**chat.model_dump(), "tag_ids": tags.get(chat.id, []), "replying": chat.id in active}
        for chat in chats
    ]


async def chat_detail(deps: ChatDeps, chat_id: int) -> dict[str, Any]:
    chat = await get_chat(deps, chat_id)
    stats = await deps.analytics.chat_stats(chat_id)
    latencies = stats.pop("latencies_ms")
    stats.update(
        answered_ratio=ratio(stats["answered"], stats["inbound"]),
        latency_p50_ms=percentile(latencies, 50),
        latency_p95_ms=percentile(latencies, 95),
    )
    return {
        "chat": chat.model_dump(),
        "stats": stats,
        "participants": await deps.analytics.participants(chat_id),
        "tag_ids": (await deps.annotations.chat_tags()).get(chat_id, []),
        "active_turns": [t.model_dump() for t in await deps.turns.active(chat_id)],
        "scheduled": await deps.schedule.list(chat_id=chat_id),
        "summaries": await deps.schedule.summaries(chat_id),
    }


async def page_messages(
    deps: ChatDeps, chat_id: int, *, before_id: int | None, after_id: int | None, limit: int
) -> list[dict[str, Any]]:
    await get_chat(deps, chat_id)
    messages = await deps.messages.page(
        chat_id, before_id=before_id, after_id=after_id, limit=limit
    )
    scores = await deps.annotations.feedback_for_chat(chat_id)
    return [{**m.model_dump(), "feedback": scores.get(m.id)} for m in messages]


async def mark_read(deps: ChatDeps, chat_id: int) -> ChatRecord:
    await get_chat(deps, chat_id)
    chat = await deps.chats.update(chat_id, unread_count=0, last_read_at=now_ms())
    deps.events.publish("chat.updated", chat.model_dump(), (f"chat:{chat_id}", "chats"))
    return chat
