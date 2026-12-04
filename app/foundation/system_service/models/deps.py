"""The collaborators the system functions use, passed as one value."""

from __future__ import annotations

from dataclasses import dataclass

from app.agent.llm_service.service import LlmManager
from app.foundation.database_service.repositories import (
    AppStateRepository,
    AuditRepository,
    TurnRepository,
)
from app.foundation.database_service.service import DatabaseManager
from app.messaging.telegram_service.service import TelegramManager

__all__ = ["SystemDeps"]


@dataclass(frozen=True)
class SystemDeps:
    database: DatabaseManager
    llm: LlmManager
    telegram: TelegramManager
    state: AppStateRepository
    audit: AuditRepository
    turns: TurnRepository
    provider_base_url: str
