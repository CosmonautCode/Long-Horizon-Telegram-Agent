"""Schemas for conversation controls and operator messages."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

__all__ = [
    "CannedIn",
    "DraftIn",
    "FeedbackIn",
    "KillSwitchIn",
    "LeaveIn",
    "MessageEditIn",
    "ModeIn",
    "ScheduleIn",
    "SendIn",
    "TagIn",
]

Text = Field(min_length=1, max_length=4000)


class ModeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Literal["active", "paused", "manual", "stopped"]
    paused_until: int | None = Field(default=None, description="epoch ms; only for 'paused'")


class LeaveIn(BaseModel):
    confirm: str = Field(min_length=1, description="the chat title or id")
    goodbye: str | None = Field(default=None, max_length=4000)


class KillSwitchIn(BaseModel):
    paused: bool


class SendIn(BaseModel):
    text: str = Text
    reply_to_message_id: int | None = None


class MessageEditIn(BaseModel):
    text: str = Text


class DraftIn(BaseModel):
    trigger_message_id: int | None = None


class ScheduleIn(BaseModel):
    text: str = Text
    send_at: int = Field(description="epoch milliseconds")


class FeedbackIn(BaseModel):
    score: Literal[-1, 0, 1]


class TagIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    color: str = Field(default="#8a8f98", pattern=r"^#[0-9a-fA-F]{6}$")


class CannedIn(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    text: str = Text
