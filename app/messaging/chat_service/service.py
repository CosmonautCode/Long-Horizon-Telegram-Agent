"""ChatManager facade: browse, annotate, search, export and inspect chats."""

from __future__ import annotations

from typing import Any

from app.foundation.common_service.models.tools import ToolSpec
from app.foundation.database_service.models import ChatRecord
from app.foundation.database_service.repositories import ChatFilter
from app.messaging.chat_service.errors import (
    ChatNotLeft,
    ChatServiceError,
    ConfirmationMismatch,
    TurnNotFound,
)
from app.messaging.chat_service.functions import annotate as chat_annotate
from app.messaging.chat_service.functions import browse as chat_browse
from app.messaging.chat_service.functions import export as chat_export
from app.messaging.chat_service.functions import inspect as chat_inspect
from app.messaging.chat_service.functions import privacy as chat_privacy
from app.messaging.chat_service.functions import tools as chat_tools
from app.messaging.chat_service.models.deps import ChatDeps

__all__ = [
    "ChatFilter",
    "ChatManager",
    "ChatNotLeft",
    "ChatServiceError",
    "ConfirmationMismatch",
    "TurnNotFound",
]


class ChatManager:
    """Orchestrates the read and annotate side of chats; stateless."""

    def __init__(self, *, deps: ChatDeps):
        self._deps = deps

    def tool_specs(self) -> list[ToolSpec]:
        """Read-only tools over the current chat's history."""
        return chat_tools.tool_specs()

    def set_tool_options(self, values: dict[str, dict[str, int]]) -> None:
        chat_tools.options.set(values)

    async def list_chats(
        self, filters: ChatFilter, *, limit: int = 50, before: int | None = None
    ) -> list[dict[str, Any]]:
        return await chat_browse.list_chats(self._deps, filters, limit=limit, before=before)

    async def get_chat(self, chat_id: int) -> ChatRecord:
        return await chat_browse.get_chat(self._deps, chat_id)

    async def chat_detail(self, chat_id: int) -> dict[str, Any]:
        return await chat_browse.chat_detail(self._deps, chat_id)

    async def page_messages(
        self,
        chat_id: int,
        *,
        before_id: int | None = None,
        after_id: int | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        return await chat_browse.page_messages(
            self._deps, chat_id, before_id=before_id, after_id=after_id, limit=limit
        )

    async def mark_read(self, chat_id: int) -> ChatRecord:
        return await chat_browse.mark_read(self._deps, chat_id)

    async def set_chat_fields(self, chat_id: int, changes: dict[str, Any]) -> ChatRecord:
        return await chat_annotate.set_chat_fields(self._deps, chat_id, changes)

    async def set_tags(self, chat_id: int, tag_ids: list[int]) -> list[int]:
        return await chat_annotate.set_tags(self._deps, chat_id, tag_ids)

    async def set_feedback(self, message_id: int, score: int) -> int:
        return await chat_annotate.set_feedback(self._deps, message_id, score)

    async def turn_detail(self, turn_id: int) -> dict[str, Any]:
        return await chat_inspect.turn_detail(self._deps, turn_id)

    async def export_chat(
        self, chat_id: int, fmt: str, *, since: int | None = None, until: int | None = None
    ) -> tuple[str, str, str]:
        return await chat_export.export_chat(self._deps, chat_id, fmt, since=since, until=until)

    async def delete_history(self, chat_id: int, confirm: str) -> int:
        return await chat_privacy.delete_history(self._deps, chat_id, confirm)

    async def remove_left_chat(self, chat_id: int, confirm: str) -> int:
        """Delete a chat the bot has left, and everything in it."""
        return await chat_privacy.remove_left_chat(self._deps, chat_id, confirm)

    async def search(self, text: str, **filters: Any) -> list[dict[str, Any]]:
        return await self._deps.queries.search(text, **filters)

    async def tags(self) -> list[dict[str, Any]]:
        return await self._deps.annotations.tags()

    async def add_tag(self, name: str, color: str) -> int:
        return await self._deps.annotations.add_tag(name, color)

    async def delete_tag(self, tag_id: int) -> None:
        await self._deps.annotations.delete_tag(tag_id)

    async def canned(self) -> list[dict[str, Any]]:
        return await self._deps.annotations.canned()

    async def add_canned(self, title: str, text: str) -> int:
        return await self._deps.annotations.add_canned(title, text)

    async def delete_canned(self, canned_id: int) -> None:
        await self._deps.annotations.delete_canned(canned_id)

    async def list_scheduled(self, chat_id: int | None = None) -> list[dict[str, Any]]:
        return await self._deps.schedule.list(chat_id=chat_id)

    async def cancel_scheduled(self, item_id: int) -> dict[str, Any]:
        return await self._deps.schedule.cancel(item_id)
