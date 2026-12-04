"""Typed errors for the prompt domain."""

from __future__ import annotations

__all__ = ["InvalidSeed", "PromptError", "PromptNotSeeded"]


class PromptError(Exception):
    """Base error for the prompt domain."""


class PromptNotSeeded(PromptError):
    """The database holds no persona or sampling yet. Call ``ensure_seeded`` first."""


class InvalidSeed(PromptError):
    """The seed files are missing or malformed."""
