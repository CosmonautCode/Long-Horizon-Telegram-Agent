"""Changes to messages and membership: edit, delete, react, poll, leave a chat."""

from __future__ import annotations

from telegram import Bot, ReactionTypeEmoji
from telegram.error import TelegramError

from app.messaging.telegram_service.errors import TelegramSendError

__all__ = ["delete_message", "edit_text", "leave_chat", "react", "send_poll"]


async def edit_text(bot: Bot, chat_id: int, message_id: int, text: str) -> None:
    try:
        await bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=text)
    except TelegramError as err:
        raise TelegramSendError(f"edit of message {message_id} failed: {err}") from err


async def delete_message(bot: Bot, chat_id: int, message_id: int) -> None:
    """Telegram allows bots to delete their messages for 48 hours in groups."""
    try:
        await bot.delete_message(chat_id=chat_id, message_id=message_id)
    except TelegramError as err:
        raise TelegramSendError(f"delete of message {message_id} failed: {err}") from err


async def leave_chat(bot: Bot, chat_id: int) -> None:
    try:
        await bot.leave_chat(chat_id=chat_id)
    except TelegramError as err:
        raise TelegramSendError(f"leaving chat {chat_id} failed: {err}") from err


async def react(bot: Bot, chat_id: int, message_id: int, emoji: str) -> None:
    try:
        await bot.set_message_reaction(
            chat_id=chat_id, message_id=message_id, reaction=[ReactionTypeEmoji(emoji)]
        )
    except TelegramError as err:
        raise TelegramSendError(f"reaction on message {message_id} failed: {err}") from err


async def send_poll(
    bot: Bot, chat_id: int, question: str, options: list[str], correct: int | None = None
) -> int:
    """A non-anonymous poll, so people can see who voted. ``correct``: a quiz's right option."""
    quiz = {"type": "quiz", "correct_option_id": correct} if correct is not None else {}
    try:
        message = await bot.send_poll(
            chat_id=chat_id, question=question, options=options, is_anonymous=False, **quiz
        )
    except TelegramError as err:
        raise TelegramSendError(f"poll in chat {chat_id} failed: {err}") from err
    return message.message_id
