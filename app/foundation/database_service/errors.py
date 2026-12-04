"""Typed errors for the persistence layer."""

from __future__ import annotations

__all__ = [
    "DatabaseError",
    "DatabaseNotConfigured",
    "MigrationError",
    "ReadOnlyQueryError",
    "RecordNotFound",
]


class DatabaseError(Exception):
    """Base error for the persistence layer. The API maps it to 503."""


class DatabaseNotConfigured(DatabaseError):
    """``configure(db_path)`` was not called before the first connection."""


class MigrationError(DatabaseError):
    """A migration failed, or an applied migration file changed."""


class RecordNotFound(DatabaseError):
    """A write targeted a row that does not exist. The API maps it to 404."""


class ReadOnlyQueryError(DatabaseError):
    """An untrusted SELECT was refused or failed. The API maps it to 422."""
