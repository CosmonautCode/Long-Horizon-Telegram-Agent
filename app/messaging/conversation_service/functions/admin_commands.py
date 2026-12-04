"""Telegram-side controls for trusted users: ``/hyena_stop``, ``/hyena_pause 2h`` and more.

Only user ids in ``ADMIN_TELEGRAM_IDS`` may use them. They call the same
control functions as the console.
"""

from __future__ import annotations

import re

from app.foundation.common_service.clock import now_ms
from app.messaging.conversation_service.functions import control as conversation_control
from app.messaging.conversation_service.models.deps import ReplyDeps
from app.messaging.telegram_service.models.inbound import InboundMessage
from app.messaging.telegram_service.service import TelegramServiceError

__all__ = ["PREFIX", "is_admin_command", "parse_duration_ms", "run"]

PREFIX = "/hyena_"
_DURATION = re.compile(r"^(\d+)\s*([mhd])$")
_UNIT_MS = {"m": 60_000, "h": 3_600_000, "d": 86_400_000}


def is_admin_command(inbound: InboundMessage, admin_ids: frozenset[int]) -> bool:
    sender = inbound.sender
    return bool(sender and sender.id in admin_ids and inbound.text.startswith(PREFIX))


def parse_duration_ms(text: str) -> int | None:
    match = _DURATION.match(text.strip().lower())
    return int(match.group(1)) * _UNIT_MS[match.group(2)] if match else None


async def run(inbound: InboundMessage, deps: ReplyDeps) -> str:
    """Apply the command and confirm it in the chat. Returns the confirmation text."""
    name, _, argument = inbound.text[len(PREFIX) :].partition(" ")
    name = name.split("@")[0].lower()
    chat_id = inbound.chat_id
    if name == "stop":
        await conversation_control.stop_now(deps, chat_id)
        answer = "Stopped. I will stay quiet here until someone resumes me."
    elif name == "pause":
        duration = parse_duration_ms(argument or "1h") or 3_600_000
        until = now_ms() + duration
        await conversation_control.set_mode(deps, chat_id, "paused", paused_until=until)
        answer = f"Paused for {argument or '1h'}."
    elif name == "resume":
        await conversation_control.set_mode(deps, chat_id, "active")
        answer = "Resumed."
    elif name == "manual":
        await conversation_control.set_mode(deps, chat_id, "manual")
        answer = "Manual mode: an operator answers here now."
    else:
        answer = "Commands: /hyena_stop, /hyena_pause 2h, /hyena_resume, /hyena_manual"
    try:
        await deps.telegram.send_text(chat_id, answer, reply_to=inbound.message_id)
    except TelegramServiceError:
        pass  # The control already applied; the confirmation is best effort.
    return answer
