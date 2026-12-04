"""Load and save the memory settings (``settings`` key ``memory.settings``, JSON)."""

from __future__ import annotations

import logging

from pydantic import ValidationError

from app.foundation.database_service.repositories import SettingsRepository
from app.mind.social_service.models.settings import MemorySettings

__all__ = ["KEY", "load", "save"]

logger = logging.getLogger(__name__)
KEY = "memory.settings"


async def load(settings: SettingsRepository) -> MemorySettings:
    raw = await settings.get(KEY)
    if not raw:
        return MemorySettings()
    try:
        return MemorySettings.model_validate_json(raw)
    except ValidationError as err:
        logger.warning("Stored memory settings do not parse; using defaults: %s", err)
        return MemorySettings()


async def save(settings: SettingsRepository, values: MemorySettings) -> MemorySettings:
    await settings.set(KEY, values.model_dump_json())
    return values
