"""Fun sends: stickers, animated dice, messages with buttons, pinned messages, sticker packs."""

from __future__ import annotations

from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.error import TelegramError

from app.messaging.telegram_service.errors import TelegramSendError
from app.messaging.telegram_service.models.inbound import StickerInfo

__all__ = ["DICE", "send_buttons", "send_dice", "send_pinned", "send_sticker", "sticker_pack"]

DICE = ("🎲", "🎯", "🏀", "⚽", "🎳", "🎰")


async def send_sticker(bot: Bot, chat_id: int, file_id: str) -> int:
    try:
        return (await bot.send_sticker(chat_id=chat_id, sticker=file_id)).message_id
    except TelegramError as err:
        raise TelegramSendError(f"sticker in chat {chat_id} failed: {err}") from err


async def send_dice(bot: Bot, chat_id: int, emoji: str) -> tuple[int, int]:
    """``(message id, value)``. Telegram rolls; the value is known as soon as it is sent."""
    try:
        message = await bot.send_dice(chat_id=chat_id, emoji=emoji)
    except TelegramError as err:
        raise TelegramSendError(f"dice in chat {chat_id} failed: {err}") from err
    return message.message_id, message.dice.value


async def send_buttons(
    bot: Bot, chat_id: int, text: str, choices: list[str], prompt_id: int
) -> int:
    """One button per choice, two per row. A tap sends back ``b:<prompt id>:<index>``."""
    buttons = [
        InlineKeyboardButton(choice, callback_data=f"b:{prompt_id}:{index}")
        for index, choice in enumerate(choices)
    ]
    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    try:
        message = await bot.send_message(
            chat_id=chat_id, text=text, reply_markup=InlineKeyboardMarkup(rows)
        )
    except TelegramError as err:
        raise TelegramSendError(f"buttons in chat {chat_id} failed: {err}") from err
    return message.message_id


async def send_pinned(bot: Bot, chat_id: int, text: str) -> int:
    """Send ``text`` and pin it quietly. Pinning in groups needs admin rights."""
    try:
        message = await bot.send_message(chat_id=chat_id, text=text)
        await bot.pin_chat_message(
            chat_id=chat_id, message_id=message.message_id, disable_notification=True
        )
    except TelegramError as err:
        raise TelegramSendError(f"pinning in chat {chat_id} failed: {err}") from err
    return message.message_id


async def sticker_pack(bot: Bot, name: str) -> list[StickerInfo]:
    """Every sticker in a public pack, by its short name (from t.me/addstickers/<name>)."""
    try:
        pack = await bot.get_sticker_set(name)
    except TelegramError as err:
        raise TelegramSendError(f"sticker pack {name!r} not found: {err}") from err
    return [
        StickerInfo(
            file_id=s.file_id, file_unique_id=s.file_unique_id, emoji=s.emoji, set_name=pack.name
        )  # fmt: skip
        for s in pack.stickers
    ]
