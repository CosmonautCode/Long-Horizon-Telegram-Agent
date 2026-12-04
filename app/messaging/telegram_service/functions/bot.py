"""The python-telegram-bot ``Application`` of the process.

Module-level state: the application and the connection state. Polling runs
inside the FastAPI event loop (no second loop, no thread).
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable, Sequence

from telegram import Bot, Update
from telegram.error import TelegramError
from telegram.ext import Application, ApplicationBuilder, BaseHandler, ContextTypes

from app.messaging.telegram_service.errors import TelegramNotRunning
from app.messaging.telegram_service.models.state import TelegramState

__all__ = ["ALLOWED_UPDATES", "configure", "get_bot", "reset", "start", "state", "stop"]

logger = logging.getLogger(__name__)

# my_chat_member: the bot was added or removed. message_reaction: reactions on messages (groups
# only where the bot is an admin). callback_query: taps on buttons under the bot's messages.
ALLOWED_UPDATES = ["message", "my_chat_member", "message_reaction", "callback_query"]

UpdateCallback = Callable[[Update, ContextTypes.DEFAULT_TYPE], Awaitable[None]]

_token: str | None = None
_application: Application | None = None
_state = TelegramState(state="disabled")


def configure(token: str | None) -> None:
    global _token, _state
    _token = token.strip() if token else None
    _state = TelegramState(state="stopped" if _token else "disabled")


def reset() -> None:
    global _token, _application, _state
    _token, _application, _state = None, None, TelegramState(state="disabled")


def state() -> TelegramState:
    return _state


def get_bot() -> Bot:
    if _application is None:
        raise TelegramNotRunning(f"telegram is {_state.state}")
    return _application.bot


async def _log_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.error("Telegram handler failed", exc_info=context.error)


async def start(handlers: Sequence[BaseHandler]) -> TelegramState:
    """Start polling. A bad token or network error sets state ``failed``; it never raises."""
    global _application, _state
    if _token is None:
        _state = TelegramState(state="disabled")
        return _state
    _state = TelegramState(state="starting")
    application = ApplicationBuilder().token(_token).concurrent_updates(True).build()
    for handler in handlers:
        application.add_handler(handler)
    application.add_error_handler(_log_error)
    try:
        await application.initialize()
        await application.start()
        await application.updater.start_polling(allowed_updates=ALLOWED_UPDATES)
    except TelegramError as err:
        _state = TelegramState(state="failed", detail=str(err))
        logger.error("Telegram start failed: %s", err)
        return _state
    _application = application
    reads_all = application.bot.can_read_all_group_messages
    if not reads_all:
        logger.warning(
            "Group privacy mode is on for @%s: in groups Telegram only sends it commands and "
            "replies to its own messages. Turn it off in @BotFather (/setprivacy), then remove "
            "the bot from each group and add it again.",
            application.bot.username,
        )
    _state = TelegramState(
        state="polling",
        bot_username=application.bot.username,
        reads_all_group_messages=reads_all,
    )
    return _state


async def stop() -> None:
    global _application, _state
    if _application is None:
        return
    application, _application = _application, None
    if application.updater and application.updater.running:
        await application.updater.stop()
    await application.stop()
    await application.shutdown()
    _state = TelegramState(state="stopped")
