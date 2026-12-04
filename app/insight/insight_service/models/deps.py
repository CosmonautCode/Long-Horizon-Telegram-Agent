"""The collaborators the insight functions use, passed as one value."""

from __future__ import annotations

from dataclasses import dataclass

from app.agent.llm_service.service import LlmManager
from app.foundation.database_service.repositories import (
    AuditRepository,
    ChatRepository,
    MessageRepository,
    ScheduleRepository,
)
from app.foundation.database_service.service import DatabaseManager

__all__ = ["InsightDeps"]


@dataclass(frozen=True)
class InsightDeps:
    database: DatabaseManager
    chats: ChatRepository
    messages: MessageRepository
    schedule: ScheduleRepository
    llm: LlmManager
    audit: AuditRepository
