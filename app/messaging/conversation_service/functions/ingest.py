"""Store an inbound message with its chat and sender."""

from __future__ import annotations

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.models import MessageRecord, UserProfile
from app.foundation.database_service.repositories import (
    ChatRepository,
    MessageRepository,
    UserRepository,
)
from app.foundation.database_service.repositories.messages import NewMessage
from app.messaging.telegram_service.models.inbound import InboundMessage

__all__ = ["SYNTHETIC_KINDS", "ingest"]

SYNTHETIC_KINDS = frozenset({"joined", "button", "follow_up"})


async def ingest(
    inbound: InboundMessage,
    *,
    chats: ChatRepository,
    users: UserRepository,
    messages: MessageRepository,
) -> MessageRecord | None:
    """Upsert chat and sender, then store the message. ``None`` for a re-delivered update."""
    now = now_ms()
    await chats.upsert(
        chat_id=inbound.chat_id,
        type=inbound.chat_type,
        title=inbound.chat_title,
        username=inbound.chat_username,
        seen_at=now,
    )
    sender = inbound.sender
    if sender is not None:
        await users.upsert(UserProfile(**sender.model_dump()), seen_at=now)
    return await messages.insert(
        NewMessage(
            chat_id=inbound.chat_id,
            direction="in",
            origin="system" if inbound.kind in SYNTHETIC_KINDS else "user",
            text=inbound.text,
            model_text=inbound.model_text,
            status="received",
            sent_at=inbound.sent_at,
            recorded_at=now,
            tg_message_id=inbound.message_id,
            tg_update_id=inbound.update_id,
            sender_user_id=sender.id if sender else None,
        )
    )
