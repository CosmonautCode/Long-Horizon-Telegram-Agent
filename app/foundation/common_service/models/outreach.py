"""Shared types for messaging another chat (plan 07): the limits a tool passes in, the answer
it gets back, and the console's request bodies."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

__all__ = ["OutboxEditIn", "OutreachPolicy", "OutreachResult"]


class OutreachPolicy(BaseModel):
    """Limits from the tool's options, read by the tool at call time."""

    model_config = ConfigDict(frozen=True)

    outbox_wait: bool = True  # every message waits for approval unless the chat skips it
    per_target_day: int = 3
    per_hour: int = 10
    abuse_limit: float = -0.5  # sentiment at or below this is refused


class OutreachResult(BaseModel):
    """What happened. ``reason`` is said to the model."""

    model_config = ConfigDict(frozen=True)

    status: Literal["sent", "queued", "refused"]
    reason: str
    outbox_id: int | None = None


class OutboxEditIn(BaseModel):
    """Approve with the text as it is, or with the operator's edit."""

    model_config = ConfigDict(extra="forbid")

    text: str | None = Field(default=None, min_length=1, max_length=4000)
