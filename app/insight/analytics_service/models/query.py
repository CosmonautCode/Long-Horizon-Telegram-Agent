"""The analytics query: time window, bucket size, viewer time zone and filters."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

__all__ = ["BUCKET_MS", "AnalyticsQuery"]

BUCKET_MS = {"hour": 3_600_000, "day": 86_400_000}


class AnalyticsQuery(BaseModel):
    """``tz_offset_min`` is the viewer's offset from UTC (e.g. 60 for UTC+1)."""

    model_config = ConfigDict(frozen=True)

    since: int
    until: int
    bucket: Literal["hour", "day"] = "day"
    tz_offset_min: int = Field(default=0, ge=-840, le=840)
    chat_id: int | None = None
    chat_type: str | None = None

    @model_validator(mode="after")
    def _window(self) -> AnalyticsQuery:
        if self.until <= self.since:
            raise ValueError("until must be after since")
        if (self.until - self.since) / BUCKET_MS[self.bucket] > 2000:
            raise ValueError("too many buckets; use a larger bucket or a shorter range")
        return self

    @property
    def bucket_ms(self) -> int:
        return BUCKET_MS[self.bucket]

    @property
    def offset_ms(self) -> int:
        return self.tz_offset_min * 60_000

    def cache_key(self, name: str) -> tuple:
        return (name, *self.model_dump().values())
