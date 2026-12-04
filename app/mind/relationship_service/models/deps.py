"""The collaborators the relationship functions need, passed as one value."""

from __future__ import annotations

from dataclasses import dataclass

from app.agent.llm_service.service import LlmManager
from app.foundation.database_service.repositories import (
    AuditRepository,
    ChatPeopleRepository,
    RelationshipRepository,
    SettingsRepository,
    UserRepository,
)

__all__ = ["RelationshipDeps"]


@dataclass(frozen=True)
class RelationshipDeps:
    repo: RelationshipRepository
    users: UserRepository
    people: ChatPeopleRepository
    settings: SettingsRepository
    audit: AuditRepository
    llm: LlmManager | None = None  # set when the worker starts; reviews need it
