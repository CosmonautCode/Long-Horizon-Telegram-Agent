"""Transport-free view of a change to the bot's own membership of a chat."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from app.messaging.telegram_service.models.inbound import Sender

__all__ = ["ChatMembership"]


class ChatMembership(BaseModel):
    """The bot was added to, promoted in, or removed from a chat.

    ``is_member`` is true for ``member``, ``administrator`` and ``creator``, and for a
    ``restricted`` bot that is still in the chat.
    """

    model_config = ConfigDict(frozen=True)

    update_id: int
    chat_id: int
    chat_type: str
    chat_title: str | None = None
    chat_username: str | None = None
    status: str
    is_member: bool
    changed_by: Sender | None = None
    at: int
