"""The collaborators the social functions need, passed as one value."""

from __future__ import annotations

from dataclasses import dataclass

from app.agent.llm_service.service import LlmManager
from app.foundation.database_service.repositories import (
    AliasRepository,
    AuditRepository,
    DiaryRepository,
    PersonLinkRepository,
    RelationshipQueryRepository,
    SettingsRepository,
    SoulRepository,
    TodoRepository,
)
from app.mind.memory_service.service import MemoryManager
from app.mind.relationship_service.service import RelationshipManager

__all__ = ["SocialDeps"]


@dataclass(frozen=True)
class SocialDeps:
    soul: SoulRepository
    diary: DiaryRepository
    aliases: AliasRepository
    todos: TodoRepository
    known: RelationshipQueryRepository
    links: PersonLinkRepository
    settings: SettingsRepository
    audit: AuditRepository
    memory: MemoryManager
    relationships: RelationshipManager
    llm: LlmManager | None = None  # set when the worker starts; the diary and self-care need it
