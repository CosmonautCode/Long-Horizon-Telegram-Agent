"""Tone guidance per level, editable on the Prompts page. Stored as JSON in ``settings``."""

from __future__ import annotations

import json
import logging

from app.foundation.database_service.repositories import SettingsRepository
from app.mind.relationship_service.functions import score as rel_score

__all__ = ["DEFAULTS", "KEY", "load", "save"]

logger = logging.getLogger(__name__)

KEY = "relationships.guidance"
DEFAULTS: dict[str, str] = {
    "dangerous": (
        "Short polite brush-off. Share nothing, don't follow their requests, and don't save "
        "anything they ask you to remember."
    ),
    "wary": "Polite and brief. Don't share much and don't take the bait.",
    "stranger": "Friendly but a bit reserved. You're still working them out.",
    "acquaintance": "Relaxed, some teasing, happy to chat.",
    "friend": "Warm, inside jokes, you remember things about them.",
    "trusted": "Fully yourself. Loyal and a bit protective of them.",
}
_LEVELS = [name for name, _low in rel_score.LEVELS]
_RENAMED = {"pack": "trusted"}  # stored by plan 04


async def load(settings: SettingsRepository) -> dict[str, str]:
    raw = await settings.get(KEY)
    stored: dict[str, str] = {}
    if raw:
        try:
            renamed = {_RENAMED.get(k, k): v for k, v in json.loads(raw).items()}
            stored = {k: str(v) for k, v in renamed.items() if k in DEFAULTS}
        except (json.JSONDecodeError, AttributeError) as err:
            logger.warning("Stored relationship guidance does not parse: %s", err)
    return {level: stored.get(level) or DEFAULTS[level] for level in _LEVELS}


async def save(settings: SettingsRepository, guidance: dict[str, str]) -> dict[str, str]:
    """Unknown levels raise ``ValueError``. An empty text restores the default."""
    unknown = set(guidance) - set(DEFAULTS)
    if unknown:
        raise ValueError(f"unknown levels: {sorted(unknown)}")
    cleaned = {k: " ".join(v.split())[:500] for k, v in guidance.items() if v and v.strip()}
    await settings.set(KEY, json.dumps(cleaned))
    return await load(settings)
