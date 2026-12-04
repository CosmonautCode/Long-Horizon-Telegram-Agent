"""Facts about a group chat that Telegram gives a bot."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

__all__ = ["GroupInfo"]


class GroupInfo(BaseModel):
    model_config = ConfigDict(frozen=True)

    description: str | None = None
    member_count: int | None = None
