"""ToolManager facade: which tools the model gets, their settings, and how they are used."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from pydantic_ai import Tool

from app.agent.tool_service.errors import ToolNotFound, ToolOptionError, ToolServiceError
from app.agent.tool_service.functions import active as tool_active
from app.agent.tool_service.functions import catalog as tool_catalog
from app.agent.tool_service.functions import config as tool_config
from app.agent.tool_service.functions import usage as tool_usage
from app.foundation.common_service.clock import now_ms
from app.foundation.common_service.models.tools import (
    ToolContext,
    ToolsConfig,
    ToolsOverview,
    ToolSpec,
    ToolUpdate,
    ToolView,
)
from app.foundation.database_service.repositories import (
    AuditRepository,
    SettingsRepository,
    ToolCallRepository,
)

__all__ = ["ToolManager", "ToolNotFound", "ToolOptionError", "ToolServiceError", "ToolSource"]


class ToolSource(Protocol):
    """A domain that owns tools: memory, chat, toolbox, relationships."""

    def tool_specs(self) -> list[ToolSpec]: ...

    def set_tool_options(self, values: dict[str, dict[str, int]]) -> None: ...


class ToolManager:
    """Orchestrates tool settings and use; stateless. The config lives in ``functions.config``."""

    def __init__(
        self,
        *,
        sources: Sequence[ToolSource],
        settings: SettingsRepository,
        calls: ToolCallRepository,
        audit: AuditRepository,
    ):
        self._sources = tuple(sources)
        self._settings = settings
        self._calls = calls
        self._audit = audit

    def active_tools(self, context: ToolContext | None = None) -> list[Tool]:
        """The tools a run sends to the model, for the person in ``context`` (their level)."""
        level = context.level if context is not None else None
        return tool_active.active_tools(self._specs(), tool_config.current(), level)

    async def load(self) -> ToolsConfig:
        """Read the stored config at startup and push the option values to the tool owner."""
        config = tool_config.parse(await self._settings.get(tool_config.KEY))
        self._apply(config)
        return config

    async def overview(self, *, days: int = 7, tz_offset_min: int = 0) -> ToolsOverview:
        until = now_ms() + 1
        since = until - days * tool_usage.DAY_MS
        rows = await self._calls.rows(since, until)
        share = await self._calls.reply_share(since, until)
        config = tool_config.current()
        return ToolsOverview(
            enabled=config.enabled,
            days=days,
            replies=share["replies"],
            replies_with_tools=share["with_tools"],
            series=tool_usage.series(rows, since, until, tz_offset_min),
            tools=self._views(config, tool_usage.per_tool(rows)),
        )

    async def recent_calls(self, *, tool_name: str | None = None, limit: int = 50) -> list[dict]:
        return await self._calls.recent(tool_name=tool_name, limit=limit)

    async def update(self, name: str, update: ToolUpdate) -> ToolView:
        config = tool_catalog.apply_update(tool_config.current(), name, update, self._specs())
        await self._save(config, "tool.update", name, update.model_dump(exclude_none=True))
        return next(v for v in self._views(config, {}) if v.name == name)

    async def set_enabled(self, enabled: bool) -> ToolsConfig:
        config = tool_config.current().model_copy(update={"enabled": enabled})
        await self._save(config, "tool.switch", "all", {"enabled": enabled})
        return config

    async def _save(self, config: ToolsConfig, action: str, target: str, detail: dict) -> None:
        await self._settings.set(tool_config.KEY, tool_config.dump(config))
        self._apply(config)
        await self._audit.add(action, target_type="tool", target_id=target, detail=detail)

    def _apply(self, config: ToolsConfig) -> None:
        tool_config.replace(config)
        values = tool_catalog.option_values(config)
        for source in self._sources:
            source.set_tool_options(values)

    def _specs(self) -> list[ToolSpec]:
        return [spec for source in self._sources for spec in source.tool_specs()]

    def _views(self, config: ToolsConfig, usage: tool_usage.ToolUsage) -> list[ToolView]:
        return tool_catalog.describe(self._specs(), config, usage)
