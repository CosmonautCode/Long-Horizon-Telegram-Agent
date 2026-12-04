"""Record the bot being added to or removed from a chat, so groups show up before any message."""

from __future__ import annotations

import logging

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.models import ChatRecord, UserProfile
from app.messaging.conversation_service.models.deps import ReplyDeps
from app.messaging.telegram_service.models.membership import ChatMembership

__all__ = ["handle_membership"]

logger = logging.getLogger(__name__)


async def handle_membership(event: ChatMembership, deps: ReplyDeps) -> ChatRecord:
    """Joining clears ``left_at``. Rejoining a chat the bot had left also makes it active again."""
    now = now_ms()
    before = await deps.chats.get(event.chat_id)
    await deps.chats.upsert(
        chat_id=event.chat_id,
        type=event.chat_type,
        title=event.chat_title,
        username=event.chat_username,
        seen_at=now,
    )
    if event.changed_by is not None:
        await deps.users.upsert(UserProfile(**event.changed_by.model_dump()), seen_at=now)
    if event.is_member:
        fields: dict[str, object] = {"left_at": None}
        if before is not None and before.left_at is not None:
            fields.update(mode="active", paused_until=None)
        action = "chat.joined"
    else:
        fields, action = {"left_at": event.at}, "chat.removed"
    chat = await deps.chats.update(event.chat_id, **fields)
    by = event.changed_by.id if event.changed_by else None
    detail = {"status": event.status, "by_user_id": by}
    await deps.audit.add(action, target_type="chat", target_id=event.chat_id, detail=detail)
    logger.info("Bot %s chat %s (%s)", action.split(".")[1], event.chat_id, event.chat_title)
    topics = (f"chat:{chat.id}", "chats", "system")
    deps.events.publish("chat.updated", chat.model_dump(), topics)
    return chat
