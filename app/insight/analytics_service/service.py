"""AnalyticsManager facade: overview tiles and the analytics views."""

from __future__ import annotations

from typing import Any

from app.agent.prompt_service.service import PromptManager
from app.foundation.database_service.repositories import (
    AliasRepository,
    AnalyticsRepository,
    DenRepository,
    GraphQueryRepository,
    PersonLinkRepository,
    RelationshipQueryRepository,
)
from app.insight.analytics_service.functions import cache as analytics_cache
from app.insight.analytics_service.functions import den as analytics_den
from app.insight.analytics_service.functions import graph as analytics_graph
from app.insight.analytics_service.functions import report as analytics_report
from app.insight.analytics_service.models.query import AnalyticsQuery
from app.messaging.telegram_service.service import TelegramManager
from app.mind.memory_service.service import MemoryManager

__all__ = ["AnalyticsManager", "AnalyticsQuery"]

MADE_BY = "CosmonautCode"  # shown as "Made by ..." on the Overview and the den


class AnalyticsManager:
    """Orchestrates analytics; stateless. Results are cached for a few seconds."""

    def __init__(
        self,
        *,
        repo: AnalyticsRepository,
        context_tokens: int,
        den: DenRepository,
        memory: MemoryManager,
        prompts: PromptManager,
        telegram: TelegramManager,
        known: RelationshipQueryRepository,
        links: PersonLinkRepository,
        graph: GraphQueryRepository,
        aliases: AliasRepository,
    ):
        self._repo = repo
        self._context_tokens = context_tokens
        self._den = den
        self._memory = memory
        self._prompts = prompts
        self._telegram = telegram
        self._known = known
        self._links = links
        self._graph = graph
        self._aliases = aliases

    async def den(self, *, tz_offset_min: int = 0) -> dict[str, Any]:
        """The Overview den: who Yeena is, his pack, and fun facts from real data."""
        persona = (await self._prompts.active()).persona
        bot = self._telegram.state()
        data = await analytics_den.build(
            self._den, tz_offset_min, analytics_den.memory_count(self._memory)
        )
        info = {"name": persona.name, "username": bot.bot_username, "creator": MADE_BY}
        return {"bot": info, **data}

    async def graph(self, *, since: int, until: int) -> dict[str, Any]:
        """Knowledge graph: Yeena, the people he knows, and their links."""
        name = (await self._prompts.active()).persona.name
        return await analytics_graph.build(
            self._known, self._links, self._graph, await self._aliases.all(),
            bot_name=name or "Yeena", since=since, until=until,
        )  # fmt: skip

    async def overview(self, *, tz_offset_min: int = 0) -> dict[str, Any]:
        return await analytics_cache.cached(
            ("overview", tz_offset_min),
            lambda: analytics_report.overview(self._repo, tz_offset_min),
        )

    async def view(
        self,
        name: str,
        query: AnalyticsQuery,
        *,
        dimension: str = "sampling",
        ids: list[int] | None = None,
    ) -> dict[str, Any]:
        key = (*query.cache_key(name), dimension, tuple(ids or ()))
        return await analytics_cache.cached(
            key,
            lambda: analytics_report.build(
                self._repo,
                name,
                query,
                context_tokens=self._context_tokens,
                dimension=dimension,
                ids=ids,
            ),
        )
