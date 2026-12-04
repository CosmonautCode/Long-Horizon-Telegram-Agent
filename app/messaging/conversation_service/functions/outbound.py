"""Send a bot message to Telegram and store it, with ``sent`` or ``send_failed`` status."""

from __future__ import annotations

import logging

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.models import MessageRecord
from app.foundation.database_service.repositories.messages import NewMessage
from app.messaging.conversation_service.models.deps import ReplyDeps
from app.messaging.telegram_service.service import TelegramServiceError

__all__ = ["send_and_store"]

logger = logging.getLogger(__name__)


async def send_and_store(
    *,
    chat_id: int,
    text: str,
    reply_to_tg: int | None,
    turn_id: int | None,
    deps: ReplyDeps,
    origin: str = "bot",
    quote: str | None = None,
) -> MessageRecord | None:
    """One stored row per reply. Its ``tg_message_id`` is the first Telegram part."""
    status, tg_ids = "sent", []
    try:
        tg_ids = await deps.telegram.send_text(chat_id, text, reply_to=reply_to_tg, quote=quote)
    except TelegramServiceError as err:
        logger.warning("Reply to chat %s not delivered: %s", chat_id, err)
        status = "send_failed"
    now = now_ms()
    stored = await deps.messages.insert(
        NewMessage(
            chat_id=chat_id,
            direction="out",
            origin=origin,
            text=text,
            status=status,
            sent_at=now,
            recorded_at=now,
            tg_message_id=tg_ids[0] if tg_ids else None,
            turn_id=turn_id,
        )
    )
    if stored is not None:
        deps.events.publish("message.created", stored.model_dump(), (f"chat:{chat_id}",))
    return stored
