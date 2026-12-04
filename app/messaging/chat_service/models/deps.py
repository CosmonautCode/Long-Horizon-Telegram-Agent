"""The repositories the chat functions use, passed as one value."""

from __future__ import annotations

from dataclasses import dataclass

from app.foundation.database_service.repositories import (
    AnalyticsRepository,
    AnnotationRepository,
    AuditRepository,
    ChatRepository,
    MessageQueryRepository,
    MessageRepository,
    ScheduleRepository,
    ToolCallRepository,
    TurnRepository,
)
from app.foundation.events_service.service import EventsManager

__all__ = ["ChatDeps"]


@dataclass(frozen=True)
class ChatDeps:
    chats: ChatRepository
    messages: MessageRepository
    queries: MessageQueryRepository
    turns: TurnRepository
    annotations: AnnotationRepository
    analytics: AnalyticsRepository
    schedule: ScheduleRepository
    tool_calls: ToolCallRepository
    audit: AuditRepository
    events: EventsManager
