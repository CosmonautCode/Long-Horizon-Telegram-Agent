"""MemoryManager facade: agent memory tools and read access for the console."""

from __future__ import annotations

import asyncio
from typing import Any

from app.foundation.common_service.models.tools import ToolSpec
from app.foundation.database_service.repositories import ChatPeopleRepository
from app.mind.memory_service.errors import MemoryServiceError, MemoryStoreNotConfigured
from app.mind.memory_service.functions import archive as memory_archive
from app.mind.memory_service.functions import browse as memory_browse
from app.mind.memory_service.functions import embeddings as memory_embeddings
from app.mind.memory_service.functions import options as memory_options
from app.mind.memory_service.functions import store as memory_store
from app.mind.memory_service.functions import tagging as memory_tagging
from app.mind.memory_service.functions import tools as memory_tools
from app.mind.memory_service.models.memory import MemoryRecord

__all__ = ["MemoryManager", "MemoryServiceError", "MemoryStoreNotConfigured"]


class MemoryManager:
    """Orchestrates memory access; stateless."""

    def __init__(self, *, people: ChatPeopleRepository):
        self._people = people

    def tools(self) -> list:
        """The functions the agent may call as tools."""
        return memory_tools.tool_functions()

    def tool_specs(self) -> list[ToolSpec]:
        return memory_tools.tool_specs()

    def set_tool_options(self, values: dict[str, dict[str, int]]) -> None:
        memory_options.store.set(values)

    async def tag_legacy(self) -> dict[str, int]:
        """Link memories saved before the privacy tags to the person they name."""
        people = await self._people.names()
        return await asyncio.to_thread(memory_tagging.tag_legacy, people)

    async def set_about(self, memory_id: int, about_user_id: int | None) -> bool:
        """Operator tag: who a memory is about (``None``: nobody). Clears "needs review"."""
        return await asyncio.to_thread(
            memory_store.set_about, memory_id, about_user_id, needs_review=False
        )

    def live(self) -> list[MemoryRecord]:
        """Memories the prompt may show: not archived, not marked false. Oldest first."""
        return memory_archive.live()

    async def embed(self, text: str) -> bytes:
        """The embedding of ``text`` as bytes (loads the model on first use)."""
        vector = await asyncio.to_thread(memory_embeddings.embed, text)
        return memory_embeddings.to_blob(vector)

    async def rank(
        self, query: str, items: list[tuple[int, bytes]], limit: int
    ) -> list[tuple[float, int]]:
        return await asyncio.to_thread(memory_embeddings.rank_blobs, query, items, limit)

    async def summarise(self, text: str, originals: list[int], about_user_id: int | None) -> int:
        """Store a self-care summary and archive the originals it covers."""
        blob = await self.embed(text)
        return await asyncio.to_thread(
            memory_archive.summarise, text, blob, originals, about_user_id
        )

    async def remember(
        self,
        content: str,
        *,
        about_user_id: int | None,
        chat_id: int,
        chat_title: str | None,
        chat_type: str,
        from_private_dm: bool,
    ) -> int:
        """Save a fact picked out of a conversation in the background (source ``auto``)."""
        blob = await self.embed(content)
        return await asyncio.to_thread(
            memory_store.add, content, blob, "auto", about_user_id=about_user_id,
            chat_id=chat_id, source_chat_title=chat_title, source_chat_type=chat_type,
            from_private_dm=int(from_private_dm),
        )  # fmt: skip

    async def unarchive(self, ids: list[int]) -> int:
        return await asyncio.to_thread(memory_archive.unarchive, ids)

    async def mark_false(self, memory_id: int, value: bool) -> bool:
        return await asyncio.to_thread(memory_archive.mark_false, memory_id, value)

    def list_all(self) -> list[MemoryRecord]:
        return memory_store.all_memories()

    def delete(self, memory_id: int) -> bool:
        return memory_store.delete(memory_id)

    async def list_recent(self, limit: int = 200) -> list[dict[str, Any]]:
        return await asyncio.to_thread(memory_browse.list_recent, limit)

    async def search(self, query: str, limit: int = 20) -> list[dict[str, Any]]:
        return await asyncio.to_thread(memory_browse.search, query, limit)

    async def add(self, content: str, source: str | None = "console") -> int:
        return await asyncio.to_thread(memory_browse.add, content, source)

    async def remove(self, memory_id: int) -> bool:
        return await asyncio.to_thread(memory_store.delete, memory_id)
