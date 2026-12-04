"""Telegram action tools: react, remind, poll. Off by default; each one has limits.

A tool acts only in the chat it is answering, through the ``ToolActions`` the
conversation domain passes in the run deps. Who may use them is decided by
relationship level in ``tool_service``: not offered to wary or dangerous people.
Module-level state: which messages got a reaction, and when each chat last got a poll.
"""

from __future__ import annotations

from collections import OrderedDict

from pydantic_ai import RunContext

from app.foundation.common_service.clock import now_ms
from app.foundation.common_service.models.tools import (
    ToolActionFailed,
    ToolContext,
    ToolOption,
    ToolRun,
    actions_of,
    context_of,
)
from app.foundation.common_service.tool_options import OptionStore

__all__ = ["ALLOWED_REACTIONS", "make_poll", "options", "react", "remind", "reset"]

ALLOWED_REACTIONS = (
    "👍", "❤", "🔥", "😁", "🤣", "🤔", "👀", "🎉", "😢", "🙏",
    "👌", "💯", "🤗", "😎", "🥰", "😴", "🤯", "🏆", "🙈", "⚡",
)  # fmt: skip
_MINUTE = 60_000
_REACTED_KEEP = 2000
_NO_CHAT = "This only works inside a chat."
Ctx = RunContext[ToolRun | None]


def _specs() -> dict[str, list[ToolOption]]:
    return {
        "react": [],
        "remind": [
            ToolOption(key="max_pending", label="Most waiting per chat", default=5, minimum=1,
                       maximum=50),
            ToolOption(key="max_days", label="Furthest ahead (days)", default=30, minimum=1,
                       maximum=365),
        ],
        "make_poll": [
            ToolOption(key="cooldown_minutes", label="Minutes between polls in a chat",
                       default=10, minimum=0, maximum=1440),
        ],
    }  # fmt: skip


options = OptionStore(_specs)
_reacted: OrderedDict[tuple[int, int], None] = OrderedDict()
_last_poll: dict[int, int] = {}


def reset() -> None:
    _reacted.clear()
    _last_poll.clear()
    options.reset()


def _refusal(ctx: Ctx, tool: str) -> tuple[ToolContext | None, str | None]:
    """Who is choosing is decided before the run: wary and dangerous people are never offered
    these tools (``tool_service``). Here only the chat itself is checked."""
    where, actions = context_of(ctx), actions_of(ctx)
    if where is None or actions is None:
        return None, _NO_CHAT
    return where, None


async def react(ctx: Ctx, emoji: str) -> str:
    """React to the message you are answering with one emoji, instead of or as well as a reply.
    Allowed: 👍 ❤ 🔥 😁 🤣 🤔 👀 🎉 😢 🙏 👌 💯 🤗 😎 🥰 😴 🤯 🏆 🙈 ⚡"""
    where, refused = _refusal(ctx, "react")
    if refused:
        return refused
    emoji = emoji.strip().replace("️", "")
    if emoji not in ALLOWED_REACTIONS:
        return f"Pick one of: {' '.join(ALLOWED_REACTIONS)}"
    key = (where.chat_id, where.tg_message_id or 0)
    if where.tg_message_id is None or key in _reacted:
        return "You already reacted to this message."
    try:
        await actions_of(ctx).react(where.chat_id, where.tg_message_id, emoji)
    except ToolActionFailed as err:
        return f"Couldn't react: {err}"
    _reacted[key] = None
    while len(_reacted) > _REACTED_KEEP:
        _reacted.popitem(last=False)
    return f"Reacted with {emoji}."


async def remind(ctx: Ctx, text: str, minutes_from_now: int) -> str:
    """Send a message in this chat later, for example a reminder someone asked for.
    text: the message to send then. minutes_from_now: how long to wait."""
    where, refused = _refusal(ctx, "remind")
    if refused:
        return refused
    text = text.strip()
    if not text or len(text) > 500:
        return "The reminder needs 1 to 500 characters of text."
    max_minutes = options.get("remind", "max_days") * 1440
    if not 1 <= minutes_from_now <= max_minutes:
        return f"Pick a time from 1 minute to {max_minutes} minutes ahead."
    actions = actions_of(ctx)
    if await actions.pending_reminders(where.chat_id) >= options.get("remind", "max_pending"):
        return "This chat already has too many reminders waiting."
    send_at = (where.now or now_ms()) + minutes_from_now * _MINUTE
    try:
        item = await actions.remind(where.chat_id, text, send_at)
    except ToolActionFailed as err:
        return f"Couldn't set the reminder: {err}"
    return f"Reminder {item} set for {minutes_from_now} minutes from now."


async def make_poll(
    ctx: Ctx, question: str, answers: list[str], correct_answer: str | None = None
) -> str:
    """Start a Telegram poll in this chat. answers: 2 to 10 choices.
    correct_answer: one of the answers, to make it a quiz that shows who got it right."""
    where, refused = _refusal(ctx, "make_poll")
    if refused:
        return refused
    answers = [a.strip()[:100] for a in answers if a and a.strip()]
    question = question.strip()[:300]
    if not question or not 2 <= len(answers) <= 10:
        return "A poll needs a question and 2 to 10 answers."
    now = where.now or now_ms()
    wait = options.get("make_poll", "cooldown_minutes") * _MINUTE
    if now - _last_poll.get(where.chat_id, -wait) < wait:
        return "There was a poll here a moment ago. Wait a bit before the next one."
    correct = None
    if correct_answer:
        wanted = correct_answer.strip().casefold()
        correct = next((i for i, a in enumerate(answers) if a.casefold() == wanted), None)
        if correct is None:
            return "correct_answer must be exactly one of the answers."
    try:
        await actions_of(ctx).poll(where.chat_id, question, answers, correct)
    except ToolActionFailed as err:
        return f"Couldn't send the poll: {err}"
    _last_poll[where.chat_id] = now
    return "Quiz sent." if correct is not None else "Poll sent."
