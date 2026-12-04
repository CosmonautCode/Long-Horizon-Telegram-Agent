"""Composition root for the toolbox tools."""

from __future__ import annotations

from app.agent.toolbox_service.functions import fun as _fun
from app.agent.toolbox_service.service import ToolboxManager

__all__ = ["configure", "get_toolbox_manager"]


def configure(*, timezone: str) -> None:
    """The time zone ``current_time`` uses when the model names none."""
    _fun.configure(timezone)


def get_toolbox_manager() -> ToolboxManager:
    return ToolboxManager()
