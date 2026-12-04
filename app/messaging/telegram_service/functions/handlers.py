"""Adapt python-telegram-bot updates to the conversation domain's callbacks."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from telegram import Update
from telegram.error import TelegramError
from telegram.ext import (
    BaseHandler,
    CallbackQueryHandler,
    ChatMemberHandler,
    ContextTypes,
    MessageHandler,
    MessageReactionHandler,
    filters,
)

from app.messaging.telegram_service.functions import events as tg_events
from app.messaging.telegram_service.functions import normalize as tg_normalize
from app.messaging.telegram_service.models.callbacks import TelegramCallbacks

__all__ = ["build_handlers"]

PtbCallback = Callable[[Update, ContextTypes.DEFAULT_TYPE], Awaitable[None]]


def _adapt(convert: Callable[[Update, Any], Any], deliver: Callable[[Any], Awaitable[object]]):
    async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        event = convert(update, context)
        if event is not None:
            await deliver(event)

    return handle


def _button(deliver: Callable[[Any], Awaitable[object]]) -> PtbCallback:
    async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        tap = tg_events.to_button_tap(update)
        if tap is None:
            return
        try:
            await context.bot.answer_callback_query(tap.callback_id)  # stops the spinner
        except TelegramError:
            pass
        await deliver(tap)

    return handle


def build_handlers(callbacks: TelegramCallbacks) -> list[BaseHandler]:
    def message(update: Update, context: ContextTypes.DEFAULT_TYPE):
        return tg_normalize.to_inbound(
            update, bot_username=context.bot.username, bot_id=context.bot.id
        )

    def joined(update: Update, context: ContextTypes.DEFAULT_TYPE):
        return tg_events.to_joined(update, bot_id=context.bot.id)

    handlers: list[BaseHandler] = [
        MessageHandler(
            filters.TEXT | filters.CAPTION | filters.Sticker.ALL,
            _adapt(message, callbacks.on_message),
        ),
        MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, _adapt(joined, callbacks.on_message)),
    ]
    if callbacks.on_membership is not None:
        handlers.append(ChatMemberHandler(
            _adapt(lambda u, _c: tg_normalize.to_membership(u), callbacks.on_membership),
            ChatMemberHandler.MY_CHAT_MEMBER,
        ))  # fmt: skip
    if callbacks.on_reaction is not None:
        handlers.append(MessageReactionHandler(
            _adapt(lambda u, _c: tg_events.to_reaction(u), callbacks.on_reaction)
        ))  # fmt: skip
    if callbacks.on_button is not None:
        handlers.append(CallbackQueryHandler(_button(callbacks.on_button)))
    return handlers
