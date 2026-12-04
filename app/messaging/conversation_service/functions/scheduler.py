"""Scheduled operator messages.

Module-level state: the background loop task. ``main`` starts it in the
lifespan and stops it on shutdown. Each due message is sent once.
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import suppress

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.service import DatabaseError
from app.messaging.conversation_service.errors import ChatNotFound
from app.messaging.conversation_service.functions import operator as conversation_operator
from app.messaging.conversation_service.functions import telegram_events as conversation_events
from app.messaging.conversation_service.models.deps import ReplyDeps
from app.messaging.telegram_service.service import TelegramServiceError

__all__ = ["INTERVAL_SECONDS", "run_due", "schedule", "start", "stop"]

logger = logging.getLogger(__name__)

INTERVAL_SECONDS = 15.0

_task: asyncio.Task | None = None


async def schedule(deps: ReplyDeps, chat_id: int, text: str, send_at: int) -> dict:
    if await deps.chats.get(chat_id) is None:
        raise ChatNotFound(chat_id)
    item = await deps.schedule.add(chat_id=chat_id, text=text, send_at=send_at)
    await deps.audit.add(
        "message.scheduled", target_type="chat", target_id=chat_id, detail={"send_at": send_at}
    )
    return item


async def run_due(deps: ReplyDeps) -> int:
    """Send every due message. Returns how many were sent."""
    sent = 0
    for item in await deps.schedule.due(now_ms()):
        if item.get("kind") == "follow_up":
            reply = await conversation_events.handle_follow_up(
                deps, item["chat_id"], item["note"] or item["text"]
            )
            await deps.schedule.finish(
                item["id"], status="sent" if reply else "failed",
                message_id=reply.id if reply else None,
                error=None if reply else "no reply was written",
            )  # fmt: skip
            sent += int(reply is not None)
            continue
        try:
            message = await conversation_operator.send_as_bot(
                deps, item["chat_id"], item["text"], source="scheduled"
            )
        except (ChatNotFound, TelegramServiceError) as err:
            await deps.schedule.finish(item["id"], status="failed", error=str(err))
            continue
        ok = message is not None and message.status == "sent"
        await deps.schedule.finish(
            item["id"],
            status="sent" if ok else "failed",
            message_id=message.id if message else None,
            error=None if ok else "telegram did not accept the message",
        )
        sent += int(ok)
    return sent


async def _loop(deps: ReplyDeps) -> None:
    while True:
        try:
            await run_due(deps)
        except DatabaseError as err:  # one bad cycle must not stop the scheduler
            logger.error("Scheduled message cycle failed: %s", err)
        await asyncio.sleep(INTERVAL_SECONDS)


def start(deps: ReplyDeps) -> None:
    global _task
    if _task is None or _task.done():
        _task = asyncio.create_task(_loop(deps))


async def stop() -> None:
    global _task
    if _task is not None:
        _task.cancel()
        with suppress(asyncio.CancelledError):
            await _task
    _task = None
