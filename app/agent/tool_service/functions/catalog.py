"""The console's view of each tool, and validated changes to the stored config."""

from __future__ import annotations

from collections.abc import Sequence

from pydantic_ai import Tool

from app.agent.tool_service.errors import ToolNotFound, ToolOptionError
from app.agent.tool_service.functions import active as tool_active
from app.agent.tool_service.functions.usage import ToolUsage
from app.foundation.common_service.models.tools import (
    ToolOption,
    ToolOptionView,
    ToolsConfig,
    ToolSettings,
    ToolSpec,
    ToolUpdate,
    ToolView,
)

__all__ = ["apply_update", "describe", "option_values"]


def describe(specs: Sequence[ToolSpec], config: ToolsConfig, usage: ToolUsage) -> list[ToolView]:
    """One view per tool, with the JSON schema of its parameters exactly as the model sees it."""
    views = []
    for spec in specs:
        settings = config.tools.get(spec.name, ToolSettings())
        default = tool_active.default_description(spec.func)
        views.append(
            ToolView(
                name=spec.name,
                group=spec.group,
                enabled=tool_active.is_enabled(spec, config),
                default_description=default,
                description=settings.description or default,
                custom_description=bool(settings.description),
                wary_allowed=tool_active.wary_allowed(spec, config),
                parameters=Tool(spec.func).function_schema.json_schema,
                options=[
                    ToolOptionView(**o.model_dump(), value=settings.options.get(o.key, o.default))
                    for o in spec.options
                ],
                **usage.get(spec.name, {}),
            )
        )
    return views


def _checked_options(name: str, given: dict[str, int], specs: Sequence[ToolOption]) -> dict:
    by_key = {o.key: o for o in specs}
    for key, value in given.items():
        spec = by_key.get(key)
        if spec is None:
            raise ToolOptionError(f"{name} has no option {key!r}")
        if not spec.minimum <= value <= spec.maximum:
            raise ToolOptionError(f"{key} must be {spec.minimum} to {spec.maximum}")
    return given


def apply_update(
    config: ToolsConfig, name: str, update: ToolUpdate, specs: Sequence[ToolSpec]
) -> ToolsConfig:
    """The config with ``update`` applied to tool ``name``. Raises on unknown names or values."""
    spec = next((s for s in specs if s.name == name), None)
    if spec is None:
        raise ToolNotFound(f"No tool named {name!r}")
    settings = config.tools.get(name, ToolSettings())
    changes: dict[str, object] = {}
    if update.enabled is not None:
        changes["enabled"] = update.enabled
    if update.wary is not None:
        changes["wary"] = update.wary
    if update.description is not None:
        changes["description"] = update.description.strip() or None
    if update.options is not None:
        checked = _checked_options(name, update.options, spec.options)
        changes["options"] = {**settings.options, **checked}
    tools = {**config.tools, name: settings.model_copy(update=changes)}
    return config.model_copy(update={"tools": tools})


def option_values(config: ToolsConfig) -> dict[str, dict[str, int]]:
    return {name: dict(s.options) for name, s in config.tools.items() if s.options}
