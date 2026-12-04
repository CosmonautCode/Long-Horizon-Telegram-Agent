"""Outbound calls: text (split at Telegram's 4096-character limit), typing, bio lookup."""

from __future__ import annotations

from telegram import Bot, ReplyParameters
from telegram.constants import ChatAction
from telegram.error import BadRequest, TelegramError

from app.messaging.telegram_service.errors import TelegramSendError

__all__ = ["MAX_TEXT_LENGTH", "fetch_bio", "send_text", "send_typing", "split_text"]

MAX_TEXT_LENGTH = 4096


def split_text(text: str, limit: int = MAX_TEXT_LENGTH) -> list[str]:
    """Split on paragraph, line or word breaks where possible. Never returns empty parts."""
    parts: list[str] = []
    rest = text.strip()
    while len(rest) > limit:
        window = rest[:limit]
        cut = max(window.rfind("\n\n"), window.rfind("\n"), window.rfind(" "))
        cut = cut if cut > limit // 2 else limit
        parts.append(rest[:cut].rstrip())
        rest = rest[cut:].lstrip()
    if rest:
        parts.append(rest)
    return parts


async def send_text(
    bot: Bot, chat_id: int, text: str, reply_to: int | None = None, quote: str | None = None
) -> list[int]:
    """Send ``text`` in one or more messages. Returns the Telegram message ids.

    ``quote``: part of the replied-to message to show as a quote. If Telegram rejects the
    quote (it must match the message exactly), the reply is sent without it.
    """
    ids: list[int] = []
    for index, part in enumerate(split_text(text)):
        reply = None
        if index == 0 and reply_to is not None:
            reply = ReplyParameters(
                message_id=reply_to, allow_sending_without_reply=True, quote=quote or None
            )
        try:
            sent = await bot.send_message(chat_id=chat_id, text=part, reply_parameters=reply)
        except BadRequest as err:
            if reply is None or not reply.quote:
                raise TelegramSendError(f"send to chat {chat_id} failed: {err}") from err
            reply = ReplyParameters(message_id=reply_to, allow_sending_without_reply=True)
            try:
                sent = await bot.send_message(chat_id=chat_id, text=part, reply_parameters=reply)
            except TelegramError as retry_err:
                raise TelegramSendError(f"send to chat {chat_id} failed: {retry_err}") from err
        except TelegramError as err:
            raise TelegramSendError(f"send to chat {chat_id} failed: {err}") from err
        ids.append(sent.message_id)
    return ids


async def send_typing(bot: Bot, chat_id: int) -> None:
    try:
        await bot.send_chat_action(chat_id=chat_id, action=ChatAction.TYPING)
    except TelegramError as err:
        raise TelegramSendError(f"typing in chat {chat_id} failed: {err}") from err


async def fetch_bio(bot: Bot, chat_id: int) -> str | None:
    """The bio of a private chat's user. ``None`` when Telegram does not give one."""
    try:
        chat = await bot.get_chat(chat_id)
    except TelegramError:
        return None
    return chat.bio
