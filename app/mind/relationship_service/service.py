"""RelationshipManager facade: sentiment and trust per person, built from conversations."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from app.agent.llm_service.service import LlmManager
from app.foundation.common_service.models.tools import ToolSpec
from app.foundation.database_service.models import MessageRecord, RelationshipRecord
from app.mind.relationship_service.errors import (
    RelationshipError,
    RelationshipNotFound,
    ReviewFailed,
    SentimentUnavailable,
)
from app.mind.relationship_service.functions import guidance as rel_guidance
from app.mind.relationship_service.functions import jobs as rel_jobs
from app.mind.relationship_service.functions import operator as rel_operator
from app.mind.relationship_service.functions import options as rel_options
from app.mind.relationship_service.functions import reactions as rel_reactions
from app.mind.relationship_service.functions import sentiment as rel_sentiment
from app.mind.relationship_service.functions import tools as rel_tools
from app.mind.relationship_service.functions import track as rel_track
from app.mind.relationship_service.functions import views as rel_views
from app.mind.relationship_service.functions import worker as rel_worker
from app.mind.relationship_service.models.deps import RelationshipDeps

__all__ = [
    "RelationshipError",
    "RelationshipManager",
    "RelationshipNotFound",
    "ReviewFailed",
    "SentimentUnavailable",
]


class RelationshipManager:
    """Orchestrates relationships; stateless. The queue lives in ``functions.worker``."""

    def __init__(self, *, deps: RelationshipDeps):
        self._deps = deps

    def observe(self, message: MessageRecord) -> None:
        """Queue an inbound message addressed to the bot for scoring. Never blocks a reply."""
        if message.sender_user_id is None or not message.text.strip():
            return
        job = rel_worker.Job(
            kind="observe", user_id=message.sender_user_id, message_id=message.id, text=message.text
        )
        rel_worker.submit(job)

    async def reply_context(
        self, user_id: int | None, name: str | None
    ) -> tuple[int | None, str | None]:
        """``(trust, instruction block)`` for the person a reply is for."""
        return await rel_views.reply_context(self._deps, user_id, name)

    def start(self, llm: LlmManager) -> None:
        deps = replace(self._deps, llm=llm)
        rel_worker.start(lambda job: rel_jobs.handle(job, deps), lambda: rel_jobs.decay(deps))

    async def stop(self) -> None:
        await rel_worker.stop()

    async def drain(self, llm: LlmManager | None = None) -> int:
        """Run queued jobs now (tests and the console's "process now")."""
        deps = replace(self._deps, llm=llm)
        return await rel_worker.drain(lambda job: rel_jobs.handle(job, deps))

    async def list(self) -> list[dict[str, Any]]:
        return await rel_views.listing(self._deps)

    async def detail(self, user_id: int) -> dict[str, Any]:
        return await rel_views.detail(self._deps, user_id)

    async def stats(self, days: int = 30) -> dict[str, Any]:
        return await rel_views.stats(self._deps, days)

    async def set_trust(
        self, user_id: int, trust: int, reason: str | None, feeling: int | None = None
    ) -> RelationshipRecord:
        return await rel_operator.set_trust(self._deps, user_id, trust, reason, feeling)

    async def set_private_dms(self, user_id: int, on: bool) -> RelationshipRecord:
        return await rel_operator.set_private_dms(self._deps, user_id, on)

    async def unblock(self, user_id: int) -> RelationshipRecord:
        return await rel_operator.unblock(self._deps, user_id)

    async def react(self, user_id: int, emoji: str) -> int:
        """A reaction on one of his messages: returns its score and nudges feeling (capped)."""
        score = rel_reactions.score_of(emoji)
        await rel_reactions.nudge(self._deps, user_id, score)
        return score

    async def get(self, user_id: int) -> RelationshipRecord | None:
        return await self._deps.repo.get(user_id)

    async def set_locked(self, user_id: int, locked: bool) -> RelationshipRecord:
        return await rel_operator.set_locked(self._deps, user_id, locked)

    async def set_enabled(self, user_id: int, enabled: bool) -> RelationshipRecord:
        return await rel_operator.set_enabled(self._deps, user_id, enabled)

    async def reset(self, user_id: int) -> RelationshipRecord:
        return await rel_operator.reset(self._deps, user_id)

    async def guidance(self) -> dict[str, str]:
        return await rel_guidance.load(self._deps.settings)

    async def save_guidance(self, guidance: dict[str, str]) -> dict[str, str]:
        return await rel_guidance.save(self._deps.settings, guidance)

    async def score_text(self, text: str) -> float | None:
        """Sentiment of any text, -1 to 1. ``None`` when the local model is not available."""
        return await rel_sentiment.score_or_none(text)

    async def ensure_creator(self) -> RelationshipRecord | None:
        """Start-up: hold the creator at the trust floor."""
        return await rel_track.ensure_creator(self._deps)

    def tool_specs(self) -> list[ToolSpec]:
        return rel_tools.tool_specs()

    def set_tool_options(self, values: dict[str, dict[str, int]]) -> None:
        rel_options.store.set(values)
