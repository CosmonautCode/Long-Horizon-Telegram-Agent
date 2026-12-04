"""Typed errors for the tool domain."""

from __future__ import annotations

__all__ = ["ToolNotFound", "ToolOptionError", "ToolServiceError"]


class ToolServiceError(Exception):
    """Base error for the tool domain."""


class ToolNotFound(ToolServiceError):
    """No tool has this name."""


class ToolOptionError(ToolServiceError, ValueError):
    """An option key is unknown or its value is out of range."""
