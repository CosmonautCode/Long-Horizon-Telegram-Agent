"""Composition root for the Telegram adapter."""

from __future__ import annotations

from app.messaging.telegram_service.functions import bot as _bot
from app.messaging.telegram_service.service import TelegramManager

__all__ = ["configure", "get_telegram_manager"]


def configure(token: str | None) -> None:
    """Set the bot token. ``None`` or blank leaves Telegram ``disabled``."""
    _bot.configure(token)


def get_telegram_manager() -> TelegramManager:
    return TelegramManager()
