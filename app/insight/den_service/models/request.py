"""The den page's request: Telegram's signed ``initData`` and the viewer's time zone."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

__all__ = ["ClientLog", "DenRequest"]


class DenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    init_data: str = Field(default="", max_length=8192)
    tz: int = Field(default=0, ge=-840, le=840)


class ClientLog(BaseModel):
    """What the den page reports about itself, for the bot's log."""

    kind: str = Field(default="", max_length=20)
    message: str = Field(default="", max_length=500)
    platform: str = Field(default="", max_length=60)
    has_init_data: bool = False
    agent: str = Field(default="", max_length=200)
