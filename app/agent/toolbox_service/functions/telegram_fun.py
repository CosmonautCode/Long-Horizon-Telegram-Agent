"""Telegram fun tools: stickers, animated dice, buttons, pinning, quoting, follow-ups.

Each acts only in the chat being answered, through ``ToolRun.actions``. Wary people only get
``send_dice`` and ``quote`` (see the catalog); dangerous people get no tools.
"""

from __future__ import annotations

from pydantic_ai import RunContext

from app.foundation.common_service.clock import now_ms
from app.foundation.common_service.models.tools import (
    ToolActionFailed,
    ToolRun,
    actions_of,
    context_of,
)

__all__ = ["DICE", "ask_with_buttons", "follow_up", "pin", "quote", "send_dice", "send_sticker"]

DICE = {"dice": "🎲", "darts": "🎯", "basketball": "🏀", "football": "⚽", "bowling": "🎳",
        "slots": "🎰"}  # fmt: skip
_NO_CHAT = "This only works inside a chat."
_MINUTE = 60_000
Ctx = RunContext[ToolRun | None]


def _where(ctx: Ctx):
    where, actions = context_of(ctx), actions_of(ctx)
    return (where, actions) if where is not None and actions is not None else (None, None)


async def send_sticker(ctx: Ctx, emoji: str) -> str:
    """Send one of your stickers, now and then, like a person would, not in every reply.
    emoji: the sticker's emoji, or a word from its label (e.g. "laughing"). The answer tells you
    what the sticker shows; the emoji alone may not (a hyena sticker can be tagged 🐶)."""
    where, actions = _where(ctx)
    if where is None:
        return _NO_CHAT
    try:
        sent = await actions.sticker(where.chat_id, emoji.strip())
        if sent:
            return f"Sent: {sent}."
        available = await actions.sticker_menu()
    except ToolActionFailed as err:
        return f"Couldn't send the sticker: {err}"
    if not available:
        return "You have no stickers yet."
    return "No sticker matches that. Your stickers, by pack:\n" + "\n".join(available)


async def send_dice(ctx: Ctx, kind: str = "dice") -> str:
    """Roll an animated Telegram dice everyone can see, and learn the result.
    kind: dice (1-6), darts (6 is a bullseye), basketball or football (4-5 scores),
    bowling (6 is a strike) or slots (64 is the jackpot)."""
    where, actions = _where(ctx)
    if where is None:
        return _NO_CHAT
    emoji = DICE.get(kind.strip().casefold())
    if emoji is None:
        return "kind must be one of: " + ", ".join(DICE)
    try:
        value = await actions.dice(where.chat_id, emoji)
    except ToolActionFailed as err:
        return f"Couldn't roll: {err}"
    return f"Rolled {emoji}: {value}."


async def ask_with_buttons(ctx: Ctx, question: str, choices: list[str]) -> str:
    """Send a question with 2 to 6 tappable buttons (games, quick choices). When someone taps
    one, you get a message saying who tapped what, and you answer that."""
    where, actions = _where(ctx)
    if where is None:
        return _NO_CHAT
    choices = [c.strip()[:40] for c in choices if c and c.strip()]
    if not question.strip() or not 2 <= len(choices) <= 6:
        return "Give a question and 2 to 6 short choices."
    try:
        await actions.buttons(where.chat_id, question.strip()[:300], choices)
    except ToolActionFailed as err:
        return f"Couldn't send the buttons: {err}"
    return "Buttons sent. Wait for someone to tap one."


async def pin(ctx: Ctx, text: str) -> str:
    """Post a short message and pin it in this chat, for plans or rules people should see.
    Only works where you are an admin."""
    where, actions = _where(ctx)
    if where is None:
        return _NO_CHAT
    text = text.strip()
    if not 1 <= len(text) <= 500:
        return "The pinned message needs 1 to 500 characters."
    try:
        await actions.pin(where.chat_id, text)
    except ToolActionFailed as err:
        return f"Couldn't pin it: {err}"
    return "Pinned."


async def quote(ctx: Ctx, text: str) -> str:
    """Quote part of the message you are answering, so your reply shows which bit you mean.
    text: the exact words from their message."""
    where, actions = _where(ctx)
    if where is None or where.tg_message_id is None:
        return "There is no message here to quote."
    text = text.strip()
    if not text or len(text) > 200:
        return "Quote 1 to 200 characters, copied exactly from their message."
    actions.quote = text
    return "Your reply will quote that."


async def follow_up(ctx: Ctx, minutes_from_now: int, note: str) -> str:
    """Come back to this chat later on your own: at that time you get a turn with your note
    and can write a new message. note: what you want to follow up on."""
    where, actions = _where(ctx)
    if where is None:
        return _NO_CHAT
    note = note.strip()
    if not note or len(note) > 300:
        return "The note needs 1 to 300 characters."
    if not 5 <= minutes_from_now <= 30 * 1440:
        return "Pick a time from 5 minutes to 30 days ahead."
    try:
        item = await actions.follow_up(
            where.chat_id, note, (where.now or now_ms()) + minutes_from_now * _MINUTE
        )
    except ToolActionFailed as err:
        return f"Couldn't plan the follow-up: {err}"
    return f"Follow-up {item} planned for {minutes_from_now} minutes from now."
