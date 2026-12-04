"""Request bodies for the relationship and memory-tag routes."""

from __future__ import annotations

from pydantic import BaseModel, Field

__all__ = ["GuidanceIn", "LockIn", "MemoryAboutIn", "TrustIn", "TrackingIn"]


class TrustIn(BaseModel):
    trust: int = Field(ge=0, le=100)
    feeling: int | None = Field(default=None, ge=-100, le=100)
    reason: str | None = Field(default=None, max_length=200)


class LockIn(BaseModel):
    locked: bool


class TrackingIn(BaseModel):
    enabled: bool


class GuidanceIn(BaseModel):
    """Tone guidance per level. An empty text restores that level's default."""

    guidance: dict[str, str]


class MemoryAboutIn(BaseModel):
    """Who a memory is about. ``None``: a general fact about nobody."""

    about_user_id: int | None = None
