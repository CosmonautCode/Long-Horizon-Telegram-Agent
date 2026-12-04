"""Request bodies for the knowledge graph's person-to-person links (plan 07)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

__all__ = ["LinkIn", "LinkPatch"]


class LinkPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: str = Field(min_length=1, max_length=40)
    reason: str | None = Field(default=None, max_length=200)


class LinkIn(LinkPatch):
    user_a: int
    user_b: int
