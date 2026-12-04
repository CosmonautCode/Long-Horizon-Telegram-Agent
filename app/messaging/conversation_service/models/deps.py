"""The collaborators the conversation functions need, passed as one value."""

from __future__ import annotations

from dataclasses import dataclass

from app.agent.llm_service.service import LlmManager
from app.agent.prompt_service.service import PromptManager
from app.foundation.database_service.repositories import (
    AnnotationRepository,
    AppStateRepository,
    AuditRepository,
    ChatPeopleRepository,
    ChatRepository,
    MessageQueryRepository,
    MessageRepository,
    OutboxRepository,
    ScheduleRepository,
    StickerRepository,
    ToolCallRepository,
    TurnRepository,
    UserRepository,
)
from app.foundation.events_service.service import EventsManager
from app.messaging.telegram_service.service import TelegramManager
from app.mind.relationship_service.service import RelationshipManager
from app.mind.social_service.service import SocialManager

__all__ = ["BOT_PAUSED", "ReplyDeps"]

BOT_PAUSED = "bot_paused"


@dataclass(frozen=True)
class ReplyDeps:
    chats: ChatRepository
    users: UserRepository
    messages: MessageRepository
    queries: MessageQueryRepository
    turns: TurnRepository
    state: AppStateRepository
    audit: AuditRepository
    schedule: ScheduleRepository
    tool_calls: ToolCallRepository
    people: ChatPeopleRepository
    stickers: StickerRepository
    annotations: AnnotationRepository
    outbox: OutboxRepository
    prompts: PromptManager
    relationships: RelationshipManager
    social: SocialManager
    llm: LlmManager
    telegram: TelegramManager
    events: EventsManager
    busy_reply: str
    admin_ids: frozenset[int] = frozenset()
    group_people: int = 50  # most people listed in the group block
    den_url: str | None = None  # the den Mini App (plan 10)
    den_link: str | None = None  # its t.me link, for groups
