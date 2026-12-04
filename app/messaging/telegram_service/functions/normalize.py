"""Turn a python-telegram-bot ``Update`` into a transport-free ``InboundMessage``."""

from __future__ import annotations

from telegram import Chat, ChatMember, Message, MessageEntity, Update, User

from app.messaging.telegram_service.models.inbound import InboundMessage, Sender, StickerInfo
from app.messaging.telegram_service.models.membership import ChatMembership

__all__ = ["GROUP_TYPES", "is_bot_mentioned", "to_inbound", "to_membership", "to_sender"]

GROUP_TYPES = frozenset({Chat.GROUP, Chat.SUPERGROUP})


_IN_CHAT = frozenset(
    {ChatMember.MEMBER, ChatMember.ADMINISTRATOR, ChatMember.OWNER, ChatMember.RESTRICTED}
)


def _names_bot(entity: MessageEntity, text: str, username: str, bot_id: int | None) -> bool:
    """``@bot``, ``/command@bot``, or a mention by user id (no username) of the bot."""
    if entity.type == MessageEntity.MENTION:
        return text.lstrip("@").casefold() == username
    if entity.type == MessageEntity.BOT_COMMAND and "@" in text:
        return text.rsplit("@", 1)[1].casefold() == username
    if entity.type == MessageEntity.TEXT_MENTION and entity.user is not None:
        return bot_id is not None and entity.user.id == bot_id
    return False


def is_bot_mentioned(message: Message, bot_username: str | None, bot_id: int | None = None) -> bool:
    if not bot_username:
        return False
    username = bot_username.casefold()
    entity_sets = (
        (message.entities or [], message.parse_entity),
        (message.caption_entities or [], message.parse_caption_entity),
    )
    return any(
        _names_bot(entity, entity_text(entity), username, bot_id)
        for entities, entity_text in entity_sets
        for entity in entities
    )


def to_membership(update: Update) -> ChatMembership | None:
    """The bot's own membership change, or ``None`` for any other update."""
    changed = update.my_chat_member
    if changed is None:
        return None
    chat, status = changed.chat, changed.new_chat_member.status
    still_in = status in _IN_CHAT and getattr(changed.new_chat_member, "is_member", True)
    return ChatMembership(
        update_id=update.update_id,
        chat_id=chat.id,
        chat_type=chat.type,
        chat_title=chat.title or chat.full_name,
        chat_username=chat.username,
        status=status,
        is_member=bool(still_in),
        changed_by=to_sender(changed.from_user),
        at=int(changed.date.timestamp() * 1000),
    )


def to_sender(user: User | None) -> Sender | None:
    if user is None:
        return None
    return Sender(
        id=user.id,
        username=user.username,
        first_name=user.first_name,
        last_name=user.last_name,
        language_code=user.language_code,
        is_bot=bool(user.is_bot),
    )


def _sticker(message: Message) -> StickerInfo | None:
    sticker = getattr(message, "sticker", None)
    if sticker is None:
        return None
    return StickerInfo(
        file_id=sticker.file_id,
        file_unique_id=sticker.file_unique_id,
        emoji=sticker.emoji,
        set_name=sticker.set_name,
    )


def _sticker_text(sticker: StickerInfo) -> str:
    emoji = f" {sticker.emoji}" if sticker.emoji else ""
    pack = f", pack {sticker.set_name}" if sticker.set_name else ""
    return f"[sticker{emoji}{pack}]"


def _replies_to_bot(message: Message, bot_id: int | None) -> bool:
    replied = message.reply_to_message
    return bool(bot_id and replied and replied.from_user and replied.from_user.id == bot_id)


def to_inbound(
    update: Update, *, bot_username: str | None, bot_id: int | None
) -> InboundMessage | None:
    """``None`` when the update has no chat, no message, or no text or caption."""
    message, chat = update.effective_message, update.effective_chat
    if message is None or chat is None:
        return None
    sticker = _sticker(message)
    text = message.text or message.caption or (_sticker_text(sticker) if sticker else None)
    if not text:
        return None
    sender = to_sender(update.effective_user)
    name = sender.display_name if sender else None
    model_text = f"{name}: {text}" if chat.type in GROUP_TYPES and name else text
    replied = message.reply_to_message
    return InboundMessage(
        update_id=update.update_id,
        chat_id=chat.id,
        chat_type=chat.type,
        chat_title=chat.title or name,
        chat_username=chat.username,
        message_id=message.message_id,
        sent_at=int(message.date.timestamp() * 1000),
        text=text,
        model_text=model_text,
        sender=sender,
        reply_to_message_id=replied.message_id if replied else None,
        mentions_bot=is_bot_mentioned(message, bot_username, bot_id),
        replies_to_bot=_replies_to_bot(message, bot_id),
        kind="sticker" if sticker and not (message.text or message.caption) else "text",
        sticker=sticker,
    )
