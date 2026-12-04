"""Build a reply's prompt layers (plan 05): soul, who, people, memories, recently, to-do.

``where`` (the group block) and the sender's profile and relationship line are made by the
conversation domain, which owns them, and passed in. Persona, chat rules and tools are added
by ``llm_service`` when it composes. Layers over their budget are cut here, and the number of
lines left out is recorded so the Prompt composer can show it.
"""

from __future__ import annotations

import logging

from app.foundation.common_service.clock import now_ms
from app.foundation.common_service.models.prompt_layers import PromptLayers, profile_block
from app.foundation.common_service.text_budget import estimate_tokens
from app.foundation.database_service.models import ChatRecord
from app.mind.memory_service.service import MemoryServiceError
from app.mind.social_service.functions import links as social_links
from app.mind.social_service.functions import memories as social_memories
from app.mind.social_service.functions import recently as social_recently
from app.mind.social_service.functions import roster as social_roster
from app.mind.social_service.functions import settings as social_settings
from app.mind.social_service.functions import soul as social_soul
from app.mind.social_service.functions import todo as social_todo
from app.mind.social_service.functions import worker as social_worker
from app.mind.social_service.models.deps import SocialDeps

__all__ = ["build"]

logger = logging.getLogger(__name__)


def _live_memories(deps: SocialDeps) -> list:
    """Live memories, or none when the memory store is not available (a reply still goes out)."""
    try:
        return deps.memory.live()
    except MemoryServiceError as err:
        logger.warning("Memory layer left out: %s", err)
        return []


def _join(*blocks: str | None) -> str | None:
    text = "\n\n".join(b.strip() for b in blocks if b and b.strip())
    return text or None


async def build(
    deps: SocialDeps,
    chat: ChatRecord,
    *,
    profile: dict[str, str] | None,
    where: str | None,
    relationship: str | None,
) -> PromptLayers:
    settings = await social_settings.load(deps.settings)
    known = await deps.known.known()
    private = {
        p["user_id"]: (p["first_name"] or p["username"] or str(p["user_id"]))
        for p in known
        if p["private_dms"]
    }
    people, people_cut = social_roster.build(
        known, await deps.aliases.all(), await deps.known.posters_in(chat.id),
        roster_size=settings.roster_size, budget=settings.people_budget,
        knows=social_links.knows_map(await deps.links.all()),
    )  # fmt: skip
    memories, memories_cut = social_memories.build(
        _live_memories(deps), private, chat.id, budget=settings.memory_budget
    )
    now = now_ms()
    entries = await deps.diary.since(now - social_recently.DAY_MS)
    today = None
    if settings.today_note:
        start, _end = social_worker.day_bounds(social_worker.local_day(now))
        activity = await deps.diary.activity(start, now + 1)
        today = social_recently.today_lines(activity, chat.id, now)
    recently, recently_cut = social_recently.build(
        entries, set(private), chat.id, budget=settings.recent_budget, today=today
    )
    todo, todo_cut = social_todo.build(
        await deps.todos.open_for(chat.id), budget=settings.todo_budget
    )
    threshold = settings.memory_budget * settings.selfcare_threshold // 100
    if memories_cut or estimate_tokens(memories) > threshold:
        social_worker.request_selfcare()
    return PromptLayers(
        soul=social_soul.layer(await deps.soul.with_status("active")),
        where=where,
        who=_join(profile_block(profile), relationship),
        people=people,
        memories=memories,
        recently=recently,
        todo=todo,
        budgets=settings.budgets(),
        dropped={k: v for k, v in (("people", people_cut), ("memories", memories_cut),
                                   ("recently", recently_cut), ("todo", todo_cut)) if v},
    )  # fmt: skip
