"""Chat and message API schemas. Chat ids may be negative (Telegram groups)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

__all__ = [
    "ChatOut",
    "ChatPage",
    "ChatPatch",
    "DeleteConfirm",
    "MessageOut",
    "MessagePage",
    "TagIds",
    "ExportFormat",
]


class ChatOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: int
    type: str
    title: str | None
    username: str | None
    first_seen_at: int
    last_message_at: int | None
    message_count: int
    context_epoch: int
    mode: str = "active"
    paused_until: int | None = None
    chat_prompt_id: int | None = None
    sampling_version_id: int | None = None
    nudge_text: str | None = None
    share_profile: bool = True
    notes: str | None = None
    unread_count: int = 0
    archived_at: int | None = None
    outreach_direct: bool = False
    left_at: int | None = None
    tag_ids: list[int] = []
    replying: bool = False


class ChatPage(BaseModel):
    items: list[ChatOut]
    next_before_last_message_at: int | None


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: int
    chat_id: int
    tg_message_id: int | None
    sender_user_id: int | None
    direction: str
    origin: str
    text: str
    status: str
    ignore_reason: str | None
    context_epoch: int
    turn_id: int | None
    sent_at: int
    edited_at: int | None = None
    deleted_at: int | None = None
    feedback: int | None = None


class MessagePage(BaseModel):
    items: list[MessageOut]
    next_before_id: int | None


class ChatPatch(BaseModel):
    """Only the fields that are present change."""

    model_config = ConfigDict(extra="forbid")

    notes: str | None = Field(default=None, max_length=20_000)
    share_profile: bool | None = None
    archived: bool | None = None
    outreach_direct: bool | None = None  # his messages skip the Outbox

    def changes(self) -> dict[str, Any]:
        return self.model_dump(exclude_unset=True)


class TagIds(BaseModel):
    tag_ids: list[int] = Field(max_length=50)


class DeleteConfirm(BaseModel):
    confirm: str = Field(min_length=1, max_length=300)


ExportFormat = Literal["json", "md", "csv"]
