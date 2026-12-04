"""Whether the bot answers a message, and why not."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

__all__ = ["Decision"]


class Decision(BaseModel):
    model_config = ConfigDict(frozen=True)

    answer: bool
    ignore_reason: str | None = None
