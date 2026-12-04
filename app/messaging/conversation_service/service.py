"""ConversationManager facade: message flow, operator messages and conversation controls."""

from __future__ import annotations

from typing import Any

from app.foundation.database_service.models import ChatRecord, MessageRecord, TurnRecord
from app.messaging.conversation_service.errors import (
    ChatNotFound,
    ConfirmationMismatch,
    ConversationError,
    MessageNotEditable,
    OutboxItemNotFound,
    OutboxItemNotPending,
)
from app.messaging.conversation_service.functions import control as conversation_control
from app.messaging.conversation_service.functions import drafts as conversation_drafts
from app.messaging.conversation_service.functions import handle as conversation_handle
from app.messaging.conversation_service.functions import membership as conversation_membership
from app.messaging.conversation_service.functions import operator as conversation_operator
from app.messaging.conversation_service.functions import outbox as conversation_outbox
from app.messaging.conversation_service.functions import preview as conversation_preview
from app.messaging.conversation_service.functions import queries as conversation_queries
from app.messaging.conversation_service.functions import recovery as conversation_recovery
from app.messaging.conversation_service.functions import scheduler as conversation_scheduler
from app.messaging.conversation_service.functions import stickers as conversation_stickers
from app.messaging.conversation_service.functions import telegram_events as conversation_events
from app.messaging.conversation_service.models.deps import ReplyDeps
from app.messaging.telegram_service.models.events import ButtonTap, ReactionEvent
from app.messaging.telegram_service.models.inbound import InboundMessage
from app.messaging.telegram_service.models.membership import ChatMembership

__all__ = [
    "ChatNotFound",
    "ConfirmationMismatch",
    "ConversationError",
    "ConversationManager",
    "MessageNotEditable",
    "OutboxItemNotFound",
    "OutboxItemNotPending",
]


class ConversationManager:
    """Orchestrates the conversation domain; stateless."""

    def __init__(self, *, deps: ReplyDeps):
        self._deps = deps

    async def handle_inbound(self, inbound: InboundMessage) -> MessageRecord | None:
        return await conversation_handle.handle_inbound(inbound, self._deps)

    async def stickers(self) -> list[dict[str, Any]]:
        return await conversation_stickers.shelf(self._deps)

    async def add_sticker_pack(self, name: str, enable: bool = True) -> int:
        """Add a public pack by name (from t.me/addstickers/<name>). Returns the count."""
        return await conversation_stickers.add_pack(self._deps, name, enable)

    async def set_sticker_enabled(self, file_unique_id: str, enabled: bool) -> bool:
        return await conversation_stickers.set_enabled(self._deps, file_unique_id, enabled)

    async def set_sticker_note(self, file_unique_id: str, note: str | None) -> bool:
        return await conversation_stickers.set_note(self._deps, file_unique_id, note)

    async def describe_sticker_pack(self, set_name: str, description: str | None) -> None:
        await conversation_stickers.set_pack_description(self._deps, set_name, description)

    async def handle_reaction(self, event: ReactionEvent) -> None:
        """A reaction on one of his messages: stored as feedback, nudges feeling."""
        await conversation_events.handle_reaction(event, self._deps)

    async def handle_button(self, tap: ButtonTap) -> MessageRecord | None:
        """A tap on one of his buttons, answered like a message."""
        return await conversation_events.handle_button(tap, self._deps)

    async def handle_membership(self, event: ChatMembership) -> ChatRecord:
        """The bot was added to or removed from a chat."""
        return await conversation_membership.handle_membership(event, self._deps)

    async def clear_context(self, chat_id: int) -> ChatRecord:
        return await conversation_queries.clear_context(
            self._deps.chats, self._deps.events, chat_id
        )

    async def set_mode(
        self, chat_id: int, mode: str, *, paused_until: int | None = None
    ) -> ChatRecord:
        return await conversation_control.set_mode(
            self._deps, chat_id, mode, paused_until=paused_until
        )

    async def stop_now(self, chat_id: int) -> dict[str, object]:
        return await conversation_control.stop_now(self._deps, chat_id)

    async def leave(self, chat_id: int, *, confirm: str, goodbye: str | None = None) -> ChatRecord:
        return await conversation_control.leave(self._deps, chat_id, goodbye, confirm)

    async def set_bot_paused(self, paused: bool) -> dict[str, object]:
        return await conversation_control.set_bot_paused(self._deps, paused)

    async def cancel_turn(self, turn_id: int) -> bool:
        """Stop a running reply. ``False`` when the turn is not running."""
        return await conversation_recovery.cancel_turn(self._deps, turn_id)

    async def recover(self) -> int:
        """Mark turns left unfinished by the last stop as failed. Returns the count."""
        return await conversation_recovery.fail_unfinished(self._deps)

    async def send_as_bot(
        self, chat_id: int, text: str, *, reply_to_message_id: int | None = None
    ) -> MessageRecord | None:
        return await conversation_operator.send_as_bot(
            self._deps, chat_id, text, reply_to_message_id=reply_to_message_id
        )

    async def edit_bot_message(self, message_id: int, text: str) -> MessageRecord:
        return await conversation_operator.edit_bot_message(self._deps, message_id, text)

    async def delete_bot_message(self, message_id: int) -> MessageRecord:
        return await conversation_operator.delete_bot_message(self._deps, message_id)

    async def draft_reply(
        self, chat_id: int, *, trigger_message_id: int | None = None
    ) -> TurnRecord:
        return await conversation_drafts.draft_reply(
            self._deps, chat_id, trigger_message_id=trigger_message_id
        )

    async def preview_instructions(self, chat_id: int) -> dict[str, object]:
        return await conversation_preview.preview_instructions(self._deps, chat_id)

    async def compose_prompt(
        self, chat_id: int, *, user_id: int | None, text: str = ""
    ) -> dict[str, object]:
        """The Prompt composer: the full system prompt for a chat and a person, layer by layer."""
        return await conversation_preview.compose(self._deps, chat_id, user_id=user_id, text=text)

    async def outbox(
        self, *, status: str | None = None, target_chat_id: int | None = None, limit: int = 100
    ) -> list[dict[str, Any]]:
        """Messages Yeena wants to send to other chats, newest first. Old pending ones expire."""
        return await conversation_outbox.listing(self._deps, status, target_chat_id, limit)

    async def approve_outbox(self, item_id: int, text: str | None = None) -> dict[str, Any]:
        return await conversation_outbox.approve(self._deps, item_id, text)

    async def reject_outbox(self, item_id: int) -> dict[str, Any]:
        return await conversation_outbox.reject(self._deps, item_id)

    async def schedule(self, chat_id: int, text: str, send_at: int) -> dict:
        return await conversation_scheduler.schedule(self._deps, chat_id, text, send_at)

    async def run_due_schedules(self) -> int:
        return await conversation_scheduler.run_due(self._deps)

    def start_scheduler(self) -> None:
        conversation_scheduler.start(self._deps)

    async def stop_scheduler(self) -> None:
        await conversation_scheduler.stop()
