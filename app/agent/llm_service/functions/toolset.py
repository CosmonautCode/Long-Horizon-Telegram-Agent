"""Where runs get their tools. Module-level state: the provider ``main`` registers at startup.

The provider is the tool service's ``active_tools``. Registering it at startup,
not importing it here, keeps ``llm_service`` free of the domains that own tools
(several of them call the model). With no provider, runs get no tools.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from pydantic_ai import Tool

from app.foundation.common_service.models.tools import ToolContext

__all__ = ["configure", "current", "reset"]

Provider = Callable[[ToolContext | None], Sequence[Tool]]
_provider: Provider | None = None


def configure(provider: Provider | None) -> None:
    global _provider
    _provider = provider


def reset() -> None:
    configure(None)


def current(context: ToolContext | None = None) -> list[Tool]:
    """The tools for a run answering the person in ``context`` (their level limits the set)."""
    return list(_provider(context)) if _provider is not None else []
