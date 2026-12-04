"""Typed errors for the memory domain."""

from __future__ import annotations

__all__ = ["MemoryServiceError", "MemoryStoreNotConfigured"]


class MemoryServiceError(Exception):
    """Base error for the memory domain."""


class MemoryStoreNotConfigured(MemoryServiceError):
    """``configure(db_path)`` was not called before the first store access."""
