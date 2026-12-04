"""Start a new context window: the model forgets the chat, the stored history stays."""

from __future__ import annotations

from app.foundation.database_service.models import ChatRecord
from app.foundation.database_service.repositories import ChatRepository
from app.foundation.database_service.service import RecordNotFound
from app.foundation.events_service.service import EventsManager
from app.messaging.conversation_service.errors import ChatNotFound

__all__ = ["clear_context"]


async def clear_context(chats: ChatRepository, events: EventsManager, chat_id: int) -> ChatRecord:
    """The model forgets the chat from the next turn on. Stored history stays."""
    try:
        await chats.increment_context_epoch(chat_id)
    except RecordNotFound as err:
        raise ChatNotFound(chat_id) from err
    chat = await chats.get(chat_id)
    events.publish("chat.updated", chat.model_dump(), (f"chat:{chat_id}", "chats"))
    return chat
