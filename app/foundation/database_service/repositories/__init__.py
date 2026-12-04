"""Async repositories over ``hyena.db``. Blocking sqlite work runs in a thread."""

from app.foundation.database_service.repositories.aliases import AliasRepository
from app.foundation.database_service.repositories.analytics import AnalyticsRepository
from app.foundation.database_service.repositories.annotations import AnnotationRepository
from app.foundation.database_service.repositories.app_state import AppStateRepository
from app.foundation.database_service.repositories.audit import AuditRepository
from app.foundation.database_service.repositories.chat_people import ChatPeopleRepository
from app.foundation.database_service.repositories.chats import ChatFilter, ChatRepository
from app.foundation.database_service.repositories.den import DenRepository
from app.foundation.database_service.repositories.diary import DiaryRepository
from app.foundation.database_service.repositories.graph_queries import GraphQueryRepository
from app.foundation.database_service.repositories.message_queries import MessageQueryRepository
from app.foundation.database_service.repositories.messages import MessageRepository, NewMessage
from app.foundation.database_service.repositories.outbox import OutboxRepository
from app.foundation.database_service.repositories.person_links import PersonLinkRepository
from app.foundation.database_service.repositories.prompts import PromptVersionRepository
from app.foundation.database_service.repositories.relationship_queries import (
    RelationshipQueryRepository,
)
from app.foundation.database_service.repositories.relationships import RelationshipRepository
from app.foundation.database_service.repositories.scheduled import ScheduleRepository
from app.foundation.database_service.repositories.settings import SettingsRepository
from app.foundation.database_service.repositories.soul import SoulRepository
from app.foundation.database_service.repositories.stickers import StickerRepository
from app.foundation.database_service.repositories.todos import TodoRepository
from app.foundation.database_service.repositories.tool_calls import ToolCallRepository
from app.foundation.database_service.repositories.turns import TurnRepository
from app.foundation.database_service.repositories.users import UserRepository

__all__ = [
    "GraphQueryRepository",
    "OutboxRepository",
    "PersonLinkRepository",
    "StickerRepository",
    "DenRepository",
    "TodoRepository",
    "SoulRepository",
    "RelationshipQueryRepository",
    "DiaryRepository",
    "AliasRepository",
    "AnalyticsRepository",
    "AnnotationRepository",
    "AppStateRepository",
    "AuditRepository",
    "ChatFilter",
    "ChatPeopleRepository",
    "ChatRepository",
    "MessageQueryRepository",
    "MessageRepository",
    "NewMessage",
    "PromptVersionRepository",
    "RelationshipRepository",
    "ScheduleRepository",
    "SettingsRepository",
    "ToolCallRepository",
    "TurnRepository",
    "UserRepository",
]
