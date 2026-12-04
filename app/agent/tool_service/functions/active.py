"""The tools the model gets on a run: enabled tools only, with any custom description."""

from __future__ import annotations

import inspect
from collections.abc import Callable, Sequence

from pydantic_ai import Tool

from app.foundation.common_service.models.tools import ToolsConfig, ToolSpec

__all__ = ["CLOSED_LEVELS", "active_tools", "default_description", "is_enabled", "wary_allowed"]

CLOSED_LEVELS = frozenset({"dangerous"})  # no tools at all
LIMITED_LEVELS = frozenset({"wary"})  # only tools allowed for wary people


def default_description(func: Callable[..., object]) -> str:
    return inspect.getdoc(func) or ""


def is_enabled(spec: ToolSpec, config: ToolsConfig) -> bool:
    settings = config.tools.get(spec.name)
    if settings is None or settings.enabled is None:
        return spec.default_enabled
    return settings.enabled


def wary_allowed(spec: ToolSpec, config: ToolsConfig) -> bool:
    settings = config.tools.get(spec.name)
    if settings is None or settings.wary is None:
        return spec.wary_allowed
    return settings.wary


def active_tools(
    specs: Sequence[ToolSpec], config: ToolsConfig, level: str | None = None
) -> list[Tool]:
    """The tools a run may offer, given the relationship level of the person it answers.

    Stranger and above (or untracked): every enabled tool. Wary: only tools allowed for wary
    people. Dangerous: none. The master switch off: none.
    """
    if not config.enabled or level in CLOSED_LEVELS:
        return []
    found = []
    for spec in specs:
        if not is_enabled(spec, config):
            continue
        if level in LIMITED_LEVELS and not wary_allowed(spec, config):
            continue
        settings = config.tools.get(spec.name)
        custom = settings.description if settings is not None else None
        found.append(Tool(spec.func, description=custom or default_description(spec.func)))
    return found
