"""SocialManager facade: prompt layers, soul, diary, to-do lists, aliases, memory settings."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from app.agent.llm_service.service import LlmManager
from app.foundation.common_service.models.prompt_layers import PromptLayers
from app.foundation.common_service.models.tools import ToolSpec
from app.foundation.database_service.models import ChatRecord
from app.mind.social_service.errors import (
    DiaryEntryNotFound,
    SocialError,
    SoulEntryNotFound,
    TodoNotFound,
)
from app.mind.social_service.functions import autosave as social_autosave
from app.mind.social_service.functions import layers as social_layers
from app.mind.social_service.functions import links as social_links
from app.mind.social_service.functions import privacy as social_privacy
from app.mind.social_service.functions import settings as social_settings
from app.mind.social_service.functions import soul as social_soul
from app.mind.social_service.functions import time_zones as social_time_zones
from app.mind.social_service.functions import todos as social_todos
from app.mind.social_service.functions import tools as social_tools
from app.mind.social_service.functions import worker as social_worker
from app.mind.social_service.models.deps import SocialDeps
from app.mind.social_service.models.settings import MemorySettings

__all__ = [
    "DiaryEntryNotFound",
    "MemorySettings",
    "SocialError",
    "SocialManager",
    "SoulEntryNotFound",
    "TodoNotFound",
]


class SocialManager:
    """Orchestrates social memory; stateless. Loop state lives in ``functions.worker``."""

    def __init__(self, *, deps: SocialDeps):
        self._deps = deps

    async def layers(
        self,
        chat: ChatRecord,
        *,
        profile: dict[str, str] | None,
        where: str | None,
        relationship: str | None,
    ) -> PromptLayers:
        """Layers 1 and 4 to 9 of a reply's system prompt, cut to their budgets."""
        return await social_layers.build(
            self._deps, chat, profile=profile, where=where, relationship=relationship
        )

    # soul
    async def soul(self) -> dict[str, list[dict[str, Any]]]:
        return await social_soul.overview(self._deps.soul)

    async def decide_soul(self, entry_id: int, status: str) -> dict[str, Any]:
        return await social_soul.decide(self._deps.soul, self._deps.audit, entry_id, status)

    async def add_soul(self, text: str) -> dict[str, Any]:
        return await social_soul.operator_add(self._deps.soul, self._deps.audit, text)

    # diary
    async def diary(self, chat_id: int | None = None, limit: int = 200) -> list[dict[str, Any]]:
        return await self._deps.diary.recent(chat_id=chat_id, limit=limit)

    async def delete_diary(self, entry_id: int) -> None:
        """Remove a diary entry (the operator's choice; entries are never edited)."""
        if not await self._deps.diary.delete(entry_id):
            raise DiaryEntryNotFound(f"no diary entry {entry_id}")
        await self._deps.audit.add("diary.deleted", target_type="diary", target_id=entry_id)

    async def write_diary_now(self, chat_id: int | None, llm: LlmManager) -> int:
        return await social_worker.write_now(replace(self._deps, llm=llm), chat_id)

    async def run_nightly(self, llm: LlmManager) -> int:
        """Yesterday's entry for every chat that was active and has none yet."""
        written, _finished = await social_worker.nightly(replace(self._deps, llm=llm))
        return written

    async def run_daytime(self, llm: LlmManager) -> int:
        """Daytime diary entries for chats busy enough since their last entry."""
        return await social_worker.daytime(replace(self._deps, llm=llm))

    async def run_autosave(self, llm: LlmManager) -> int:
        """Save lasting facts from conversations that went quiet. Returns memories saved."""
        return await social_autosave.run(replace(self._deps, llm=llm))

    async def run_selfcare(self, llm: LlmManager) -> int:
        return await social_worker.selfcare_if_wanted(replace(self._deps, llm=llm), force=True)

    # to-do
    async def todos(self, scope: str, chat_id: int | None) -> list[dict[str, Any]]:
        return await social_todos.listing(self._deps.todos, scope, chat_id)

    async def add_todo(self, scope: str, chat_id: int | None, text: str) -> dict[str, Any]:
        return await social_todos.add(self._deps.todos, self._deps.audit, scope, chat_id, text)

    async def update_todo(self, item_id: int, changes: dict[str, Any]) -> dict[str, Any]:
        return await social_todos.update(self._deps.todos, item_id, changes)

    async def reorder_todos(self, ids: list[int]) -> None:
        await social_todos.reorder(self._deps.todos, ids)

    async def delete_todo(self, item_id: int) -> None:
        await social_todos.delete(self._deps.todos, item_id)

    # aliases
    async def aliases(self, user_id: int) -> list[str]:
        return await self._deps.aliases.for_user(user_id)

    async def add_alias(self, user_id: int, alias: str) -> list[str]:
        alias = " ".join(alias.split()).lstrip("@")
        if not 1 <= len(alias) <= 40:
            raise ValueError("a nickname needs 1 to 40 characters")
        await self._deps.aliases.add(user_id, alias, "operator")
        return await self._deps.aliases.for_user(user_id)

    async def remove_alias(self, user_id: int, alias: str) -> list[str]:
        await self._deps.aliases.remove(user_id, alias)
        return await self._deps.aliases.for_user(user_id)

    # settings
    async def settings(self) -> MemorySettings:
        return await social_settings.load(self._deps.settings)

    async def save_settings(self, values: MemorySettings) -> MemorySettings:
        return await social_settings.save(self._deps.settings, values)

    # lifecycle and tools
    def start(self, llm: LlmManager) -> None:
        social_worker.start(replace(self._deps, llm=llm))

    async def stop(self) -> None:
        await social_worker.stop()

    def tool_specs(self) -> list[ToolSpec]:
        social_tools.bind(self._deps)
        social_links.bind(self._deps)
        link_tool = ToolSpec(func=social_links.note_connection, group="social")
        return [*social_tools.tool_specs(), link_tool, *social_time_zones.tool_specs()]

    def copies(self, text: str, sources: list[str]) -> bool:
        """True when ``text`` repeats six or more words in a row from any source (plan 05)."""
        return social_privacy.copied(text, sources)

    async def links(self) -> list[dict[str, Any]]:
        return await self._deps.links.all()

    async def add_link(self, user_one: int, user_two: int, kind: str, reason: str | None):
        return await social_links.add(self._deps, user_one, user_two, kind, reason)

    async def update_link(self, link_id: int, kind: str, reason: str | None) -> bool:
        return await social_links.update(self._deps, link_id, kind, reason)

    async def delete_link(self, link_id: int) -> bool:
        return await social_links.delete(self._deps, link_id)

    async def seed_creator_soul(self, text: str) -> bool:
        """Add the creator soul entry once, as active. ``False`` when it was added before."""
        return await social_soul.seed_once(self._deps.soul, self._deps.audit, text)

    def set_tool_options(self, values: dict[str, dict[str, int]]) -> None:
        return None  # the social tools have no options
