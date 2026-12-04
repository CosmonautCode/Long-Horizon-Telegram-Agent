"""Health schemas shared by the API."""

from __future__ import annotations

from pydantic import BaseModel

__all__ = ["ComponentHealth", "LiveResponse", "ReadyResponse"]


class ComponentHealth(BaseModel):
    name: str
    ok: bool
    state: str | None = None
    detail: str | None = None


class LiveResponse(BaseModel):
    status: str = "alive"


class ReadyResponse(BaseModel):
    ready: bool
    components: list[ComponentHealth]
