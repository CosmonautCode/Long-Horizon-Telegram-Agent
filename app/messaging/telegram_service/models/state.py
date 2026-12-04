"""State of the Telegram connection."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

__all__ = ["TelegramState"]


class TelegramState(BaseModel):
    """``disabled`` (no token), ``starting``, ``polling``, ``stopped`` or ``failed``."""

    model_config = ConfigDict(frozen=True)

    state: str
    bot_username: str | None = None
    detail: str | None = None
    reads_all_group_messages: bool | None = None  # False: group privacy mode is on
