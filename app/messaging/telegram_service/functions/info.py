"""Facts about a group from Telegram: description and member count."""

from __future__ import annotations

from telegram import Bot
from telegram.error import TelegramError

from app.messaging.telegram_service.models.group import GroupInfo

__all__ = ["fetch_group_info"]


async def fetch_group_info(bot: Bot, chat_id: int) -> GroupInfo:
    """Each fact is ``None`` when Telegram refuses or does not give it."""
    description = members = None
    try:
        description = (await bot.get_chat(chat_id)).description
    except TelegramError:
        pass
    try:
        members = await bot.get_chat_member_count(chat_id)
    except TelegramError:
        pass
    return GroupInfo(description=description or None, member_count=members)
