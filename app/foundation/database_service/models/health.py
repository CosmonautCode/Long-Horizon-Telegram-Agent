"""Database health result."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

__all__ = ["DatabaseHealth"]


class DatabaseHealth(BaseModel):
    """Health of the database component."""

    model_config = ConfigDict(frozen=True)

    name: str = "database"
    ok: bool
    schema_version: str | None = None
    detail: str | None = None
