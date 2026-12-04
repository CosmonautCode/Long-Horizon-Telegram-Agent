"""Typed errors for the social domain."""

from __future__ import annotations

__all__ = ["DiaryEntryNotFound", "SocialError", "SoulEntryNotFound", "TodoNotFound"]


class SocialError(Exception):
    """Base error for the social domain."""


class DiaryEntryNotFound(SocialError):
    """No diary entry has this id."""


class SoulEntryNotFound(SocialError):
    """No soul entry has this id."""


class TodoNotFound(SocialError):
    """No to-do item has this id."""
