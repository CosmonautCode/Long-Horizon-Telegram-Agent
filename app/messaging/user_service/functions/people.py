"""Telegram users for the console: detail, access, notes, privacy deletion."""

from __future__ import annotations

from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.foundation.common_service import creator
from app.foundation.database_service.models import UserRecord
from app.foundation.database_service.repositories import AuditRepository, UserRepository
from app.foundation.database_service.service import RecordNotFound
from app.messaging.user_service.errors import ConfirmationMismatch, UserNotFound

__all__ = ["delete_data", "detail", "set_access", "set_notes", "update"]

_COUNTERS = ("messages", "chats", "turns", "feedback")


async def _get(users: UserRepository, user_id: int) -> UserRecord:
    user = await users.get(user_id)
    if user is None:
        raise UserNotFound(user_id)
    return user


async def detail(users: UserRepository, user_id: int) -> dict[str, Any]:
    user = await _get(users, user_id)
    rows = await users.list(q=str(user_id), limit=50)
    stats = next((row for row in rows if row["id"] == user_id), {})
    return {
        "user": user.model_dump(),
        "stats": {k: stats.get(k, 0) for k in _COUNTERS},
        "creator": creator.is_creator(user_id),
    }


async def set_access(
    users: UserRepository, audit: AuditRepository, user_id: int, access: str
) -> UserRecord:
    try:
        user = await users.set_access(user_id, access)
    except RecordNotFound as err:
        raise UserNotFound(user_id) from err
    await audit.add("user.access", target_type="user", target_id=user_id, detail={"to": access})
    return user


async def set_notes(users: UserRepository, user_id: int, notes: str | None) -> UserRecord:
    try:
        return await users.set_notes(user_id, notes or None)
    except RecordNotFound as err:
        raise UserNotFound(user_id) from err


async def delete_data(
    users: UserRepository, audit: AuditRepository, user_id: int, confirm: str
) -> dict[str, int]:
    """``confirm`` must be the user id or @username."""
    user = await _get(users, user_id)
    accepted = {str(user.id), f"@{user.username}" if user.username else ""} - {""}
    if confirm.strip() not in accepted:
        raise ConfirmationMismatch("type the user id or @username to confirm")
    counts = await users.delete_data(user_id)
    await audit.add("user.data_deleted", target_type="user", target_id=user_id, detail=counts)
    return counts


async def update(
    users: UserRepository, audit: AuditRepository, user_id: int, changes: dict[str, Any]
) -> UserRecord:
    """Apply ``access``, ``notes``, ``timezone`` and/or ``no_outreach``; return the user.
    ``ValueError`` for a time zone name that does not exist."""
    user = await _get(users, user_id)
    if changes.get("access") is not None:
        user = await set_access(users, audit, user_id, changes["access"])
    if "notes" in changes:
        user = await set_notes(users, user_id, changes["notes"])
    if "timezone" in changes:
        zone = (changes["timezone"] or "").strip() or None
        if zone is not None:
            try:
                ZoneInfo(zone)
            except (ZoneInfoNotFoundError, ValueError) as err:
                raise ValueError(f"{zone!r} is not a time zone name") from err
        await users.set_timezone(user_id, zone)
        user = await _get(users, user_id)
    if changes.get("no_outreach") is not None:
        user = await users.set_no_outreach(user_id, bool(changes["no_outreach"]))
    return user
