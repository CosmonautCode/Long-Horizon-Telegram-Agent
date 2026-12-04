"""Telegram events that are not plain messages: reactions on his messages, button taps,
and planned follow-ups. Taps and follow-ups become synthetic inbound messages and go through
the normal pipeline, so Yeena answers them like anything else.
"""

from __future__ import annotations

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.models import MessageRecord
from app.messaging.conversation_service.functions import handle as conversation_handle
from app.messaging.conversation_service.models.deps import ReplyDeps
from app.messaging.telegram_service.models import ButtonTap, InboundMessage, ReactionEvent

__all__ = ["handle_button", "handle_follow_up", "handle_reaction"]


async def handle_reaction(event: ReactionEvent, deps: ReplyDeps) -> None:
    """Reactions on Yeena's own messages are feedback; reactions on others' are ignored."""
    if event.user is None or event.user.is_bot:
        return
    message = await deps.queries.by_telegram_id(event.chat_id, event.tg_message_id)
    if message is None or message.direction != "out":
        return
    source = f"reaction:{event.user.id}"
    if not event.added:
        await deps.annotations.clear_feedback(message.id, source)
        return
    score = await deps.relationships.react(event.user.id, event.added[-1])
    await deps.annotations.set_feedback(message.id, source, score)
    deps.events.publish("message.feedback", {"message_id": message.id, "score": score},
                        (f"chat:{event.chat_id}",))  # fmt: skip


async def handle_button(tap: ButtonTap, deps: ReplyDeps) -> MessageRecord | None:
    """``[Alex tapped "Rock" on: Rock, paper or scissors?]``, answered like a message."""
    try:
        _b, prompt_id, index = tap.data.split(":")
        prompt = await deps.stickers.button_prompt(int(prompt_id))
        choice = prompt["choices"][int(index)] if prompt else None
    except (ValueError, IndexError):
        return None
    if prompt is None or choice is None:
        return None
    name = tap.user.display_name or tap.user.username or "Someone"
    text = f'[{name} tapped "{choice}" on: {prompt["question"]}]'
    inbound = InboundMessage(
        update_id=None, chat_id=tap.chat_id, chat_type=tap.chat_type, chat_title=tap.chat_title,
        message_id=None, sent_at=now_ms(), text=text, model_text=text, sender=tap.user,
        kind="button", addressed=True,
    )  # fmt: skip
    return await conversation_handle.handle_inbound(inbound, deps)


async def handle_follow_up(deps: ReplyDeps, chat_id: int, note: str) -> MessageRecord | None:
    """A follow-up Yeena planned is due: he gets a fresh turn with his note."""
    chat = await deps.chats.get(chat_id)
    if chat is None or chat.left_at is not None:
        return None
    text = f"[Time for the follow-up you planned: {note}]"
    inbound = InboundMessage(
        update_id=None, chat_id=chat.id, chat_type=chat.type, chat_title=chat.title,
        message_id=None, sent_at=now_ms(), text=text, model_text=text, kind="follow_up",
        addressed=True,
    )  # fmt: skip
    return await conversation_handle.handle_inbound(inbound, deps)
