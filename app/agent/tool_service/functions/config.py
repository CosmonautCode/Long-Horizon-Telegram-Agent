"""The current tool config. Module-level state: loaded at startup, replaced on each save.

The config is stored as one JSON value in the ``settings`` table under ``KEY``.
A stored value that does not parse falls back to the defaults (all tools on).
"""

from __future__ import annotations

import logging

from pydantic import ValidationError

from app.foundation.common_service.models.tools import ToolsConfig

__all__ = ["KEY", "current", "dump", "parse", "replace", "reset"]

logger = logging.getLogger(__name__)

KEY = "tools.config"
_config = ToolsConfig()


def current() -> ToolsConfig:
    return _config


def replace(config: ToolsConfig) -> None:
    global _config
    _config = config


def reset() -> None:
    replace(ToolsConfig())


def parse(raw: str | None) -> ToolsConfig:
    if not raw:
        return ToolsConfig()
    try:
        return ToolsConfig.model_validate_json(raw)
    except ValidationError as err:
        logger.warning("Stored tool config does not parse; using defaults: %s", err)
        return ToolsConfig()


def dump(config: ToolsConfig) -> str:
    return config.model_dump_json(exclude_defaults=True)
