"""Keep Telegram's "typing…" indicator on while a reply is generated.

Telegram clears the indicator after about 5 seconds, so it is re-sent every 4.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from app.messaging.telegram_service.service import TelegramManager, TelegramServiceError

__all__ = ["INTERVAL_SECONDS", "keep_typing"]

logger = logging.getLogger(__name__)

INTERVAL_SECONDS = 4.0


async def _loop(telegram: TelegramManager, chat_id: int, interval: float) -> None:
    while True:
        try:
            await telegram.send_typing(chat_id)
        except TelegramServiceError as err:
            logger.info("Typing indicator stopped for chat %s: %s", chat_id, err)
            return
        await asyncio.sleep(interval)


@asynccontextmanager
async def keep_typing(telegram: TelegramManager, chat_id: int) -> AsyncIterator[None]:
    task = asyncio.create_task(_loop(telegram, chat_id, INTERVAL_SECONDS))
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
