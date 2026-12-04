"""The Telegram actions a tool may take, bound to the conversation's collaborators.

The toolbox's action tools call these through ``ToolRun.actions``. Each action is recorded
like an operator action: a stored outbound message or a schedule item, and an audit entry.
Failures become ``ToolActionFailed``, so the tool can tell the model instead of failing the
reply. ``quote`` is kept on the object and used when the reply itself is sent.
"""

from __future__ import annotations

import random
from collections.abc import Awaitable
from typing import TypeVar

from app.foundation.common_service.clock import now_ms
from app.foundation.common_service.models.outreach import OutreachPolicy, OutreachResult
from app.foundation.common_service.models.tools import ToolActionFailed, ToolContext
from app.foundation.database_service.repositories.messages import NewMessage
from app.foundation.database_service.service import DatabaseError
from app.messaging.conversation_service.errors import ChatNotFound
from app.messaging.conversation_service.functions import outreach as conversation_outreach
from app.messaging.conversation_service.functions import stickers as conversation_stickers
from app.messaging.conversation_service.models.deps import ReplyDeps
from app.messaging.telegram_service.service import TelegramServiceError

__all__ = ["ChatActions"]

T = TypeVar("T")
_FAILURES = (TelegramServiceError, DatabaseError, ChatNotFound)


async def _guarded(action: Awaitable[T]) -> T:
    try:
        return await action
    except _FAILURES as err:
        raise ToolActionFailed(str(err)) from err


class ChatActions:
    """Implements ``app.foundation.common_service.models.tools.ToolActions`` for one reply."""

    def __init__(self, deps: ReplyDeps, turn_id: int | None = None, trigger_text: str = ""):
        self._deps = deps
        self._turn_id = turn_id
        self._trigger_text = trigger_text  # the message being answered; checks "on request"
        self._outreach_done = False  # one message to another chat per reply
        self.quote: str | None = None  # set by the quote tool; used when the reply is sent

    async def _stored(self, chat_id: int, text: str, tg_id: int | None, action: str) -> None:
        now = now_ms()
        stored = await self._deps.messages.insert(
            NewMessage(
                chat_id=chat_id, direction="out", origin="bot", text=text, status="sent",
                sent_at=now, recorded_at=now, tg_message_id=tg_id, turn_id=self._turn_id,
            )
        )  # fmt: skip
        if stored is not None:
            self._deps.events.publish("message.created", stored.model_dump(), (f"chat:{chat_id}",))
        await self._deps.audit.add(f"tool.{action}", target_type="chat", target_id=chat_id)

    async def react(self, chat_id: int, tg_message_id: int, emoji: str) -> None:
        await _guarded(self._deps.telegram.react(chat_id, tg_message_id, emoji))
        await self._deps.audit.add(
            "tool.react", target_type="chat", target_id=chat_id, detail={"emoji": emoji}
        )

    async def _schedule(self, chat_id: int, text: str, send_at: int, kind: str, note=None) -> int:
        if await self._deps.chats.get(chat_id) is None:
            raise ToolActionFailed(f"chat {chat_id} not found")
        item = await _guarded(
            self._deps.schedule.add(
                chat_id=chat_id, text=text, send_at=send_at, kind=kind, note=note
            )  # fmt: skip
        )
        await self._deps.audit.add(f"tool.{kind}", target_type="chat", target_id=chat_id,
                                   detail={"send_at": send_at})  # fmt: skip
        return int(item["id"])

    async def remind(self, chat_id: int, text: str, send_at: int) -> int:
        return await self._schedule(chat_id, text, send_at, "message")

    async def follow_up(self, chat_id: int, note: str, at: int) -> int:
        return await self._schedule(chat_id, f"(follow-up) {note}", at, "follow_up", note)

    async def pending_reminders(self, chat_id: int) -> int:
        items = await self._deps.schedule.list(chat_id=chat_id)
        return sum(1 for item in items if item["status"] == "pending")

    async def poll(
        self, chat_id: int, question: str, options: list[str], correct: int | None = None
    ) -> None:
        tg_id = await _guarded(self._deps.telegram.send_poll(chat_id, question, options, correct))
        label = "Quiz" if correct is not None else "Poll"
        text = "\n".join([f"{label}: {question}", *(f"- {o}" for o in options)])
        await self._stored(chat_id, text, tg_id, "poll")

    async def sticker_menu(self) -> list[str]:
        return conversation_stickers.menu(await self._deps.stickers.enabled())

    async def sticker(self, chat_id: int, pick: str) -> str | None:
        """Send a random enabled sticker whose emoji is ``pick`` or whose label contains it.
        Returns what was sent, described; ``None`` when nothing matches."""
        found = await self._deps.stickers.enabled_matching(pick)
        if not found:
            return None
        choice = random.choice(found)
        tg_id = await _guarded(self._deps.telegram.send_sticker(chat_id, choice["file_id"]))
        what = conversation_stickers.describe(choice)
        await self._stored(chat_id, f"[sticker {what}]", tg_id, "sticker")
        return what

    async def dice(self, chat_id: int, emoji: str) -> int:
        tg_id, value = await _guarded(self._deps.telegram.send_dice(chat_id, emoji))
        await self._stored(chat_id, f"[{emoji} rolled {value}]", tg_id, "dice")
        return value

    async def buttons(self, chat_id: int, question: str, choices: list[str]) -> None:
        prompt_id = await self._deps.stickers.add_buttons(chat_id, None, question, choices)
        tg_id = await _guarded(
            self._deps.telegram.send_buttons(chat_id, question, choices, prompt_id)
        )
        await self._deps.stickers.set_button_message(prompt_id, tg_id)
        await self._stored(
            chat_id, f"{question} [buttons: {' | '.join(choices)}]", tg_id, "buttons"
        )

    async def pin(self, chat_id: int, text: str) -> None:
        tg_id = await _guarded(self._deps.telegram.send_pinned(chat_id, text))
        await self._stored(chat_id, f"[pinned] {text}", tg_id, "pin")

    async def message_chat(
        self,
        where: ToolContext,
        to: str,
        text: str,
        why: str,
        on_request: bool,
        policy: OutreachPolicy,
    ) -> OutreachResult:
        if self._outreach_done:
            return OutreachResult(status="refused", reason="One message to another chat per reply.")
        result = await _guarded(
            conversation_outreach.send_or_queue(
                self._deps,
                where,
                self._trigger_text,
                to,
                text,
                why,
                on_request,
                policy,
                self._turn_id,
            )  # fmt: skip
        )
        if result.status != "refused":
            self._outreach_done = True
        return result
