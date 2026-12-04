"""The sender profile given to the model, with the bio cached in ``tg_users``."""

from __future__ import annotations

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.models import UserRecord
from app.foundation.database_service.repositories import UserRepository
from app.messaging.telegram_service.service import TelegramManager, TelegramNotRunning

__all__ = ["BIO_TTL_MS", "build_profile"]

BIO_TTL_MS = 24 * 60 * 60 * 1000


async def _fresh_bio(
    user: UserRecord, chat_id: int, users: UserRepository, telegram: TelegramManager
) -> str | None:
    if user.bio_fetched_at and now_ms() - user.bio_fetched_at < BIO_TTL_MS:
        return user.bio
    try:
        bio = await telegram.fetch_bio(chat_id)
    except TelegramNotRunning:
        return user.bio
    await users.set_bio(user.id, bio, now_ms())
    return bio


async def build_profile(
    *,
    chat_id: int,
    chat_type: str,
    sender_user_id: int | None,
    users: UserRepository,
    telegram: TelegramManager,
) -> dict[str, str] | None:
    """Name, @username and bio of the sender. Telegram gives bios only in private chats."""
    if sender_user_id is None:
        return None
    user = await users.get(sender_user_id)
    if user is None:
        return None
    if chat_type == "private":
        bio = await _fresh_bio(user, chat_id, users, telegram)
    else:
        bio = user.bio
    name = " ".join(part for part in (user.first_name, user.last_name) if part)
    profile = {
        "name": name or None,
        "username": f"@{user.username}" if user.username else None,
        "bio": bio,
    }
    return {key: value for key, value in profile.items() if value} or None
