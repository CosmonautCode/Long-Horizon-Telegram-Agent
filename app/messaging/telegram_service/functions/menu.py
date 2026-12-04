"""The den Mini App's entry points: the bot's menu button and a "/den" button (plan 10).

Telegram allows ``web_app`` buttons only in private chats; in groups a plain link to the
Mini App's ``t.me/<bot>/<app>`` address is used instead (set up in @BotFather with /newapp).
"""

from __future__ import annotations

from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup, MenuButtonWebApp, WebAppInfo
from telegram.error import TelegramError

from app.messaging.telegram_service.errors import TelegramSendError

__all__ = ["BUTTON_TEXT", "send_den_button", "set_den_button"]

BUTTON_TEXT = "Yeena's den"


async def set_den_button(bot: Bot, url: str) -> None:
    """Make the menu button next to the message box open the den, in every private chat."""
    try:
        await bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(text=BUTTON_TEXT, web_app=WebAppInfo(url=url))
        )
    except TelegramError as err:
        raise TelegramSendError(f"setting the den menu button failed: {err}") from err


async def send_den_button(
    bot: Bot, chat_id: int, text: str, *, private: bool, url: str | None, link: str | None
) -> int:
    """Send ``text`` with a button that opens the den. Returns the message id."""
    if private and url:
        button = InlineKeyboardButton(BUTTON_TEXT, web_app=WebAppInfo(url=url))
    elif link:
        button = InlineKeyboardButton(BUTTON_TEXT, url=link)
    else:
        button = None
    markup = InlineKeyboardMarkup([[button]]) if button else None
    try:
        sent = await bot.send_message(chat_id=chat_id, text=text, reply_markup=markup)
    except TelegramError as err:
        raise TelegramSendError(f"sending the den button failed: {err}") from err
    return sent.message_id
