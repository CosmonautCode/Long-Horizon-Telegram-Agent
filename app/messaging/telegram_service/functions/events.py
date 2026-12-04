"""Turn non-message updates into transport-free events: joins, reactions, button taps."""

from __future__ import annotations

from telegram import Update

from app.messaging.telegram_service.functions import normalize as tg_normalize
from app.messaging.telegram_service.models.events import ButtonTap, ReactionEvent
from app.messaging.telegram_service.models.inbound import InboundMessage

__all__ = ["to_button_tap", "to_joined", "to_reaction"]


def _emoji(reactions) -> tuple[str, ...]:
    return tuple(r.emoji for r in reactions or () if getattr(r, "emoji", None))


def to_joined(update: Update, *, bot_id: int | None) -> InboundMessage | None:
    """``[Alex and Bob joined the group]``, from Alex. ``None`` when only bots joined."""
    message, chat = update.effective_message, update.effective_chat
    if message is None or chat is None or not message.new_chat_members:
        return None
    people = [u for u in message.new_chat_members if not u.is_bot and u.id != bot_id]
    if not people:
        return None
    names = [tg_normalize.to_sender(u).display_name or u.username or "someone" for u in people]
    who = names[0] if len(names) == 1 else ", ".join(names[:-1]) + f" and {names[-1]}"
    text = f"[{who} joined the group]"
    return InboundMessage(
        update_id=update.update_id, chat_id=chat.id, chat_type=chat.type,
        chat_title=chat.title, chat_username=chat.username, message_id=message.message_id,
        sent_at=int(message.date.timestamp() * 1000), text=text, model_text=text,
        sender=tg_normalize.to_sender(people[0]), kind="joined", addressed=True,
    )  # fmt: skip


def to_reaction(update: Update) -> ReactionEvent | None:
    changed = update.message_reaction
    if changed is None:
        return None
    old, new = set(_emoji(changed.old_reaction)), set(_emoji(changed.new_reaction))
    return ReactionEvent(
        chat_id=changed.chat.id,
        tg_message_id=changed.message_id,
        user=tg_normalize.to_sender(changed.user),
        added=tuple(sorted(new - old)),
        removed=tuple(sorted(old - new)),
    )


def to_button_tap(update: Update) -> ButtonTap | None:
    query = update.callback_query
    if query is None or not query.data or query.message is None:
        return None
    chat = query.message.chat
    return ButtonTap(
        callback_id=query.id, chat_id=chat.id, chat_type=chat.type, chat_title=chat.title,
        tg_message_id=query.message.message_id, data=query.data,
        user=tg_normalize.to_sender(query.from_user),
    )  # fmt: skip
