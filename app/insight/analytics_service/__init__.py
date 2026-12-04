"""Composition root for analytics."""

from __future__ import annotations

from app.agent.prompt_service import get_prompt_manager
from app.config import get_settings
from app.foundation.database_service import (
    get_alias_repository,
    get_analytics_repository,
    get_den_repository,
    get_graph_query_repository,
    get_person_link_repository,
    get_relationship_query_repository,
)
from app.insight.analytics_service.service import AnalyticsManager
from app.messaging.telegram_service import get_telegram_manager
from app.mind.memory_service import get_memory_manager

__all__ = ["get_analytics_manager"]


def get_analytics_manager() -> AnalyticsManager:
    return AnalyticsManager(
        repo=get_analytics_repository(),
        context_tokens=get_settings().LLM_CONTEXT_TOKENS,
        den=get_den_repository(),
        memory=get_memory_manager(),
        prompts=get_prompt_manager(),
        telegram=get_telegram_manager(),
        known=get_relationship_query_repository(),
        links=get_person_link_repository(),
        graph=get_graph_query_repository(),
        aliases=get_alias_repository(),
    )
