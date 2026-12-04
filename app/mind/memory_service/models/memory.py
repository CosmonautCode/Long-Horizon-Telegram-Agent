"""One saved memory."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

__all__ = ["MemoryRecord"]


class MemoryRecord(BaseModel):
    """A fact or note the agent saved. ``embedding`` is a float32 vector as bytes."""

    model_config = ConfigDict(frozen=True)

    id: int
    content: str
    embedding: bytes
    source: str | None = None
    created_at: str
    scope: str = "global"
    about_user_id: int | None = None
    chat_id: int | None = None
    saved_by_user_id: int | None = None
    needs_review: bool = False
    tagged: bool = True
    kind: str = "memory"
    summary_of: str | None = None
    archived: bool = False
    source_chat_title: str | None = None
    source_chat_type: str | None = None
    speaker_name: str | None = None
    from_private_dm: bool = False
    marked_false: bool = False
