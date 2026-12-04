"""Composition root for insights."""

from __future__ import annotations

from app.agent.llm_service import get_llm_manager
from app.foundation.database_service import (
    get_audit_repository,
    get_chat_repository,
    get_database_manager,
    get_message_repository,
    get_schedule_repository,
)
from app.insight.insight_service.models.deps import InsightDeps
from app.insight.insight_service.service import InsightManager

__all__ = ["get_insight_manager"]


def get_insight_manager() -> InsightManager:
    deps = InsightDeps(
        database=get_database_manager(),
        chats=get_chat_repository(),
        messages=get_message_repository(),
        schedule=get_schedule_repository(),
        llm=get_llm_manager(),
        audit=get_audit_repository(),
    )
    return InsightManager(deps=deps)
