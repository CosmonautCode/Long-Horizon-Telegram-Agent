"""Composition root for the data layer."""

from __future__ import annotations

from pathlib import Path

from app.foundation.database_service.functions import connection as _connection
from app.foundation.database_service.repositories import (
    AliasRepository,
    AnalyticsRepository,
    AnnotationRepository,
    AppStateRepository,
    AuditRepository,
    ChatPeopleRepository,
    ChatRepository,
    DenRepository,
    DiaryRepository,
    GraphQueryRepository,
    MessageQueryRepository,
    MessageRepository,
    OutboxRepository,
    PersonLinkRepository,
    PromptVersionRepository,
    RelationshipQueryRepository,
    RelationshipRepository,
    ScheduleRepository,
    SettingsRepository,
    SoulRepository,
    StickerRepository,
    TodoRepository,
    ToolCallRepository,
    TurnRepository,
    UserRepository,
)
from app.foundation.database_service.service import DatabaseManager

__all__ = [
    "get_graph_query_repository",
    "get_outbox_repository",
    "get_person_link_repository",
    "get_sticker_repository",
    "get_den_repository",
    "get_alias_repository",
    "get_diary_repository",
    "get_relationship_query_repository",
    "get_soul_repository",
    "get_todo_repository",
    "configure",
    "get_analytics_repository",
    "get_annotation_repository",
    "get_app_state_repository",
    "get_audit_repository",
    "get_message_query_repository",
    "get_prompt_version_repository",
    "get_relationship_repository",
    "get_schedule_repository",
    "get_chat_people_repository",
    "get_chat_repository",
    "get_database_manager",
    "get_message_repository",
    "get_settings_repository",
    "get_tool_call_repository",
    "get_turn_repository",
    "get_user_repository",
]


def configure(db_path: Path) -> None:
    """Point every repository at ``db_path``. Call once at start-up."""
    _connection.configure(db_path)


def get_database_manager() -> DatabaseManager:
    """Backups go next to the configured database file, in ``backups/``."""
    return DatabaseManager(backup_dir=_connection.get_db_path().parent / "backups")


def get_chat_repository() -> ChatRepository:
    return ChatRepository()


def get_user_repository() -> UserRepository:
    return UserRepository()


def get_message_repository() -> MessageRepository:
    return MessageRepository()


def get_turn_repository() -> TurnRepository:
    return TurnRepository()


def get_settings_repository() -> SettingsRepository:
    return SettingsRepository()


def get_app_state_repository() -> AppStateRepository:
    return AppStateRepository()


def get_audit_repository() -> AuditRepository:
    return AuditRepository()


def get_prompt_version_repository() -> PromptVersionRepository:
    return PromptVersionRepository()


def get_annotation_repository() -> AnnotationRepository:
    return AnnotationRepository()


def get_schedule_repository() -> ScheduleRepository:
    return ScheduleRepository()


def get_message_query_repository() -> MessageQueryRepository:
    return MessageQueryRepository()


def get_analytics_repository() -> AnalyticsRepository:
    return AnalyticsRepository()


def get_tool_call_repository() -> ToolCallRepository:
    return ToolCallRepository()


def get_chat_people_repository() -> ChatPeopleRepository:
    return ChatPeopleRepository()


def get_relationship_repository() -> RelationshipRepository:
    return RelationshipRepository()


def get_alias_repository() -> AliasRepository:
    return AliasRepository()


def get_diary_repository() -> DiaryRepository:
    return DiaryRepository()


def get_relationship_query_repository() -> RelationshipQueryRepository:
    return RelationshipQueryRepository()


def get_soul_repository() -> SoulRepository:
    return SoulRepository()


def get_todo_repository() -> TodoRepository:
    return TodoRepository()


def get_den_repository() -> DenRepository:
    return DenRepository()


def get_sticker_repository() -> StickerRepository:
    return StickerRepository()


def get_outbox_repository() -> OutboxRepository:
    return OutboxRepository()


def get_person_link_repository() -> PersonLinkRepository:
    return PersonLinkRepository()


def get_graph_query_repository() -> GraphQueryRepository:
    return GraphQueryRepository()
