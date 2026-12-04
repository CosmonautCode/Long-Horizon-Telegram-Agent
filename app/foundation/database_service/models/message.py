"""Row model for ``messages``."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

__all__ = ["Direction", "MessageRecord", "Origin"]

Direction = Literal["in", "out"]
Origin = Literal["user", "bot", "operator", "system"]


class MessageRecord(BaseModel):
    """One stored message, inbound or outbound."""

    model_config = ConfigDict(frozen=True)

    id: int
    chat_id: int
    tg_message_id: int | None = None
    tg_update_id: int | None = None
    sender_user_id: int | None = None
    direction: Direction
    origin: Origin
    text: str
    model_text: str | None = None
    reply_to_message_id: int | None = None
    status: str
    ignore_reason: str | None = None
    context_epoch: int
    turn_id: int | None = None
    sent_at: int
    recorded_at: int
    edited_at: int | None = None
    deleted_at: int | None = None
