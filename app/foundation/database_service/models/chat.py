"""Row model for ``chats``."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

__all__ = ["ChatRecord"]


class ChatRecord(BaseModel):
    """One Telegram chat. ``id`` is the Telegram chat id and may be negative."""

    model_config = ConfigDict(frozen=True)

    id: int
    type: str
    title: str | None = None
    username: str | None = None
    first_seen_at: int
    last_message_at: int | None = None
    message_count: int = 0
    context_epoch: int = 0
    mode: str = "active"
    paused_until: int | None = None
    chat_prompt_id: int | None = None
    sampling_version_id: int | None = None
    nudge_text: str | None = None
    share_profile: bool = True
    notes: str | None = None
    unread_count: int = 0
    last_read_at: int | None = None
    archived_at: int | None = None
    left_at: int | None = None
    outreach_direct: bool = False
