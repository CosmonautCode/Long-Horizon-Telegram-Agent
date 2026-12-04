"""TelegramManager facade: the bot's connection to Telegram.

This domain never imports the conversation domain. ``main.py`` injects the
inbound callback, so the dependency points one way only.
"""

from __future__ import annotations

from app.messaging.telegram_service.errors import (
    TelegramNotRunning,
    TelegramSendError,
    TelegramServiceError,
)
from app.messaging.telegram_service.functions import bot as tg_bot
from app.messaging.telegram_service.functions import handlers as tg_handlers
from app.messaging.telegram_service.functions import info as tg_info
from app.messaging.telegram_service.functions import manage as tg_manage
from app.messaging.telegram_service.functions import media as tg_media
from app.messaging.telegram_service.functions import menu as tg_menu
from app.messaging.telegram_service.functions import send as tg_send
from app.messaging.telegram_service.models.callbacks import TelegramCallbacks
from app.messaging.telegram_service.models.group import GroupInfo
from app.messaging.telegram_service.models.inbound import StickerInfo
from app.messaging.telegram_service.models.state import TelegramState

__all__ = [
    "TelegramManager",
    "TelegramNotRunning",
    "TelegramSendError",
    "TelegramServiceError",
]


class TelegramManager:
    """Orchestrates polling and outbound calls; stateless."""

    async def start(self, callbacks: TelegramCallbacks) -> TelegramState:
        return await tg_bot.start(tg_handlers.build_handlers(callbacks))

    async def stop(self) -> None:
        await tg_bot.stop()

    def state(self) -> TelegramState:
        return tg_bot.state()

    async def send_text(
        self, chat_id: int, text: str, reply_to: int | None = None, quote: str | None = None
    ) -> list[int]:
        return await tg_send.send_text(tg_bot.get_bot(), chat_id, text, reply_to, quote)

    async def set_den_button(self, url: str) -> None:
        """The menu button opens the den Mini App (plan 10)."""
        await tg_menu.set_den_button(tg_bot.get_bot(), url)

    async def send_den_button(
        self, chat_id: int, text: str, *, private: bool, url: str | None, link: str | None
    ) -> int:
        return await tg_menu.send_den_button(
            tg_bot.get_bot(), chat_id, text, private=private, url=url, link=link
        )

    async def send_sticker(self, chat_id: int, file_id: str) -> int:
        return await tg_media.send_sticker(tg_bot.get_bot(), chat_id, file_id)

    async def send_dice(self, chat_id: int, emoji: str) -> tuple[int, int]:
        return await tg_media.send_dice(tg_bot.get_bot(), chat_id, emoji)

    async def send_buttons(
        self, chat_id: int, text: str, choices: list[str], prompt_id: int
    ) -> int:
        return await tg_media.send_buttons(tg_bot.get_bot(), chat_id, text, choices, prompt_id)

    async def send_pinned(self, chat_id: int, text: str) -> int:
        return await tg_media.send_pinned(tg_bot.get_bot(), chat_id, text)

    async def sticker_pack(self, name: str) -> list[StickerInfo]:
        return await tg_media.sticker_pack(tg_bot.get_bot(), name)

    async def send_typing(self, chat_id: int) -> None:
        await tg_send.send_typing(tg_bot.get_bot(), chat_id)

    async def fetch_bio(self, chat_id: int) -> str | None:
        return await tg_send.fetch_bio(tg_bot.get_bot(), chat_id)

    async def group_info(self, chat_id: int) -> GroupInfo:
        return await tg_info.fetch_group_info(tg_bot.get_bot(), chat_id)

    async def edit_text(self, chat_id: int, message_id: int, text: str) -> None:
        await tg_manage.edit_text(tg_bot.get_bot(), chat_id, message_id, text)

    async def delete_message(self, chat_id: int, message_id: int) -> None:
        await tg_manage.delete_message(tg_bot.get_bot(), chat_id, message_id)

    async def react(self, chat_id: int, message_id: int, emoji: str) -> None:
        await tg_manage.react(tg_bot.get_bot(), chat_id, message_id, emoji)

    async def send_poll(
        self, chat_id: int, question: str, options: list[str], correct: int | None = None
    ) -> int:
        return await tg_manage.send_poll(tg_bot.get_bot(), chat_id, question, options, correct)

    async def leave_chat(self, chat_id: int) -> None:
        await tg_manage.leave_chat(tg_bot.get_bot(), chat_id)
