"""Composition root for the chat domain."""

from __future__ import annotations

from app.foundation.database_service import (
    get_analytics_repository,
    get_annotation_repository,
    get_audit_repository,
    get_chat_repository,
    get_message_query_repository,
    get_message_repository,
    get_schedule_repository,
    get_tool_call_repository,
    get_turn_repository,
)
from app.foundation.events_service import get_events_manager
from app.messaging.chat_service.models.deps import ChatDeps
from app.messaging.chat_service.service import ChatManager

__all__ = ["get_chat_manager"]


def get_chat_manager() -> ChatManager:
    deps = ChatDeps(
        chats=get_chat_repository(),
        messages=get_message_repository(),
        queries=get_message_query_repository(),
        turns=get_turn_repository(),
        annotations=get_annotation_repository(),
        analytics=get_analytics_repository(),
        schedule=get_schedule_repository(),
        tool_calls=get_tool_call_repository(),
        audit=get_audit_repository(),
        events=get_events_manager(),
    )
    return ChatManager(deps=deps)
