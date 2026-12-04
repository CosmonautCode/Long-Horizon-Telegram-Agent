"""Request schemas for users, memory, insights, retention and login."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

__all__ = ["AskIn", "LoginIn", "MemoryIn", "RetentionIn", "UserPatch"]


class UserPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    access: Literal["default", "allowed", "blocked"] | None = None
    notes: str | None = Field(default=None, max_length=10_000)
    timezone: str | None = Field(default=None, max_length=64)  # IANA name; "" clears it
    no_outreach: bool | None = None  # Yeena must not message them first


class MemoryIn(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


class RetentionIn(BaseModel):
    trace_days: int | None = Field(default=30, ge=1)
    ignored_days: int | None = Field(default=30, ge=1)
    message_days: int | None = Field(default=None, ge=1)
    dry_run: bool = True


class LoginIn(BaseModel):
    token: str = Field(min_length=1, max_length=500)
