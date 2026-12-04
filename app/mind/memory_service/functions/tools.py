"""Agent tools over the memory store. Each returns plain text for the model.

Memories are one global pool, usable in every chat (plan 05, policy P3). Each memory keeps
its provenance: who it is about, who said it, and in which chat. Memories marked false by
the operator are never returned. Archived originals (replaced by a self-care summary) are
returned only when the model asks for them.

The functions resolve ``store``, ``archive``, ``embeddings`` and ``_people`` through module
attributes, so tests can patch any boundary.
"""

from __future__ import annotations

import asyncio
import re
from typing import Any

from pydantic_ai import RunContext

from app.foundation.common_service.models.tools import ToolRun, ToolSpec, context_of
from app.foundation.database_service.repositories import ChatPeopleRepository
from app.mind.memory_service.functions import archive as memory_archive
from app.mind.memory_service.functions import embeddings as memory_embeddings
from app.mind.memory_service.functions import options as memory_options
from app.mind.memory_service.functions import store as memory_store

__all__ = [
    "clean",
    "delete_memory",
    "list_memories",
    "save_memory",
    "search_memories",
    "tool_functions",
    "tool_specs",
]

_people = ChatPeopleRepository()
_GENERAL = {"general", "nobody", "none", "everyone", "group"}
_LINK = re.compile(r"https?://\S+|www\.\S+|```.*?```", re.DOTALL)
Ctx = RunContext[ToolRun | None]


def clean(text: str) -> str:
    """Strip links and code blocks: stored attack text must not come back as a "fact"."""
    return " ".join(_LINK.sub("[removed]", text).split())


async def _about(ctx: Any, about: str) -> tuple[bool, int | None]:
    """``(found, user id)``. ``me`` is the sender, ``general`` is nobody, else anyone known."""
    where = context_of(ctx)
    wanted = about.strip().casefold()
    if wanted in _GENERAL:
        return True, None
    if wanted in {"", "me", "sender", "them", "user"}:
        return True, where.sender_user_id if where else None
    person = await _people.find_known(about)
    return (person is not None), (person["id"] if person else None)


async def save_memory(ctx: Ctx, content: str, about: str = "me") -> str:
    """Save a fact as soon as you learn it, so you remember it in every chat later: what people
    tell you about themselves or others (plans, dates, likes, pets, work, news, who is who), and
    things you promise or decide. Save often; one short sentence with the person's name.

    about: who the fact is about. "me" for the person you are talking to, "general" for a fact
    about nobody in particular, or the @username, name or nickname of anyone you know.
    """
    content = clean(content)
    if not content:
        return "Nothing to save."
    max_chars = memory_options.store.get("save_memory", "max_chars")
    if len(content) > max_chars:
        return f"Too long. Save a shorter note of at most {max_chars} characters."
    found, about_id = await _about(ctx, about)
    if not found:
        return f"You don't know anyone called {about!r}. Use 'me', 'general' or a name."
    where = context_of(ctx)
    provenance: dict[str, object] = {"about_user_id": about_id}
    if where is not None:
        provenance.update(
            chat_id=where.chat_id, saved_by_user_id=where.sender_user_id,
            source_chat_title=where.chat_title, source_chat_type=where.chat_type,
            speaker_name=where.sender_name, from_private_dm=int(where.chat_type == "private"),
        )  # fmt: skip

    def write() -> int:
        vector = memory_embeddings.embed(content)
        return memory_store.add(content, memory_embeddings.to_blob(vector), "agent", **provenance)

    return f"Saved memory {await asyncio.to_thread(write)}."


def search_memories(
    ctx: Ctx, query: str, limit: int | None = None, include_archived: bool = False
) -> str:
    """Recall memories similar in meaning to the query, from any chat.

    include_archived: also search the originals that older summaries replaced."""
    query = query.strip()
    if not query:
        return "Nothing to search for."
    default = memory_options.store.get("search_memories", "top_k")
    most = memory_options.store.get("search_memories", "max_results")
    limit = min(max(1, limit if limit is not None else default), most)
    vector = memory_embeddings.embed(query)
    pool = memory_archive.live(include_archived=include_archived)
    matches = memory_embeddings.rank(vector, pool, limit)
    if not matches:
        return "No memories found."
    return "\n".join(f"[{record.id}] {record.content}" for _score, record in matches)


def list_memories(ctx: Ctx, limit: int | None = None) -> str:
    """List recently saved memories."""
    most = memory_options.store.get("list_memories", "limit")
    limit = min(max(1, limit if limit is not None else most), most)
    records = memory_archive.live()[-limit:]
    if not records:
        return "No memories found."
    return "\n".join(f"[{record.id}] {record.content}" for record in records)


def delete_memory(ctx: Ctx, memory_id: int) -> str:
    """Delete a saved memory by its id."""
    if memory_id in {m.id for m in memory_archive.live()} and memory_store.delete(memory_id):
        return f"Deleted memory {memory_id}."
    return f"Memory {memory_id} was not found."


def tool_functions() -> list:
    return [save_memory, search_memories, list_memories, delete_memory]


def tool_specs() -> list[ToolSpec]:
    specs = memory_options.store.specs()
    writes = {"save_memory", "delete_memory"}  # not offered to wary people by default
    return [
        ToolSpec(
            func=f, group="memory", options=tuple(specs.get(f.__name__, [])),
            wary_allowed=f.__name__ not in writes,
        )
        for f in tool_functions()
    ]  # fmt: skip
