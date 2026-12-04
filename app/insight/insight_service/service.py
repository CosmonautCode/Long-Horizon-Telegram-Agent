"""InsightManager facade: AI chat summaries and questions about the data."""

from __future__ import annotations

from typing import Any

from app.insight.insight_service.errors import InsightBusy, InsightError, UnsafeQuery
from app.insight.insight_service.functions import ask_data as insight_ask
from app.insight.insight_service.functions import summarize as insight_summarize
from app.insight.insight_service.models.deps import InsightDeps

__all__ = ["InsightBusy", "InsightError", "InsightManager", "UnsafeQuery"]


class InsightManager:
    """Orchestrates insights; stateless. Insights never take model capacity from replies."""

    def __init__(self, *, deps: InsightDeps):
        self._deps = deps

    async def summarize_chat(self, chat_id: int) -> dict[str, Any]:
        return await insight_summarize.summarize_chat(self._deps, chat_id)

    async def summaries(self, chat_id: int) -> list[dict[str, Any]]:
        return await self._deps.schedule.summaries(chat_id)

    async def ask_data(self, question: str) -> dict[str, Any]:
        return await insight_ask.ask_data(self._deps, question)
