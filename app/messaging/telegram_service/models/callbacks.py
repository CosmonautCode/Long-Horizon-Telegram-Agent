"""What the conversation domain wants called for each kind of Telegram update."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from app.messaging.telegram_service.models.events import ButtonTap, ReactionEvent
from app.messaging.telegram_service.models.inbound import InboundMessage
from app.messaging.telegram_service.models.membership import ChatMembership

__all__ = ["TelegramCallbacks"]


@dataclass(frozen=True)
class TelegramCallbacks:
    """``on_message`` also gets stickers and "someone joined" events."""

    on_message: Callable[[InboundMessage], Awaitable[object]]
    on_membership: Callable[[ChatMembership], Awaitable[object]] | None = None
    on_reaction: Callable[[ReactionEvent], Awaitable[object]] | None = None
    on_button: Callable[[ButtonTap], Awaitable[object]] | None = None
