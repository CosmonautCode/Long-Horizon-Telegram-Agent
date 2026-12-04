"""Models for ``tg_users``."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

__all__ = ["UserProfile", "UserRecord"]


class UserProfile(BaseModel):
    """Telegram user fields an upsert writes. ``id`` is the Telegram user id."""

    model_config = ConfigDict(frozen=True)

    id: int
    username: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    language_code: str | None = None
    is_bot: bool = False


class UserRecord(UserProfile):
    """One stored Telegram user."""

    bio: str | None = None
    bio_fetched_at: int | None = None
    first_seen_at: int
    last_seen_at: int
    access: str = "default"
    notes: str | None = None
    timezone: str | None = None
    no_outreach: bool = False
