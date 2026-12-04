"""The repositories the prompt functions use, passed as one value."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.agent.prompt_service.models.prompt import Sampling
from app.foundation.database_service.repositories import (
    AppStateRepository,
    AuditRepository,
    ChatRepository,
    PromptVersionRepository,
    SettingsRepository,
)

__all__ = ["ACTIVE_PERSONA", "ACTIVE_SAMPLING", "PromptDeps"]

ACTIVE_PERSONA = "active_persona_version_id"
ACTIVE_SAMPLING = "active_sampling_version_id"


@dataclass(frozen=True)
class PromptDeps:
    versions: PromptVersionRepository
    state: AppStateRepository
    chats: ChatRepository
    audit: AuditRepository
    legacy_settings: SettingsRepository
    seed_dir: Path
    seed_sampling: Sampling
