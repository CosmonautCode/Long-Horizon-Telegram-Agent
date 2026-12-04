"""Decide whether the bot answers an inbound message. The first matching rule wins."""

from __future__ import annotations

from dataclasses import dataclass

from app.foundation.database_service.models import ChatRecord
from app.messaging.conversation_service.models.decision import Decision
from app.messaging.telegram_service.models.inbound import InboundMessage

__all__ = ["DecideContext", "decide"]

_GROUP_TYPES = frozenset({"group", "supergroup"})


@dataclass(frozen=True)
class DecideContext:
    chat: ChatRecord
    bot_paused: bool = False
    user_access: str | None = None
    now: int = 0


def _addressed(inbound: InboundMessage) -> Decision | None:
    """``None`` when the message is addressed to the bot; else why it is not."""
    if inbound.chat_type == "private":
        return None
    if inbound.chat_type in _GROUP_TYPES:
        if inbound.mentions_bot or inbound.addressed:  # an @mention, or a join, tap, follow-up
            return None
        return Decision(answer=False, ignore_reason="not_mentioned")
    return Decision(answer=False, ignore_reason="unsupported_chat")


def decide(inbound: InboundMessage, ctx: DecideContext) -> Decision:
    """DMs and group @mentions are answered, unless a control stops the bot."""
    if not inbound.text.strip():
        return Decision(answer=False, ignore_reason="empty")
    if inbound.sender is not None and inbound.sender.is_bot:
        return Decision(answer=False, ignore_reason="from_bot")
    not_addressed = _addressed(inbound)
    if not_addressed is not None:
        return not_addressed
    if ctx.user_access == "blocked":
        return Decision(answer=False, ignore_reason="blocked_user")
    if ctx.bot_paused:
        return Decision(answer=False, ignore_reason="bot_paused")
    mode, until = ctx.chat.mode, ctx.chat.paused_until
    if mode == "stopped":
        return Decision(answer=False, ignore_reason="stopped")
    if mode == "paused" and (until is None or until > ctx.now):
        return Decision(answer=False, ignore_reason="paused")
    if mode == "manual":
        return Decision(answer=False, ignore_reason="manual")
    return Decision(answer=True)
