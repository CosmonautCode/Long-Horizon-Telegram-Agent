"""UserManager facade: Telegram users, access control and privacy requests."""

from __future__ import annotations

from typing import Any

from app.foundation.database_service.models import UserRecord
from app.foundation.database_service.repositories import AuditRepository, UserRepository
from app.messaging.user_service.errors import ConfirmationMismatch, UserNotFound, UserServiceError
from app.messaging.user_service.functions import people as user_people

__all__ = ["ConfirmationMismatch", "UserManager", "UserNotFound", "UserServiceError"]


class UserManager:
    """Orchestrates the user domain; stateless."""

    def __init__(self, *, users: UserRepository, audit: AuditRepository):
        self._users = users
        self._audit = audit

    async def list(
        self, *, q: str | None = None, access: str | None = None, limit: int = 200
    ) -> list[dict[str, Any]]:
        return await self._users.list(q=q, access=access, limit=limit)

    async def detail(self, user_id: int) -> dict[str, Any]:
        return await user_people.detail(self._users, user_id)

    async def set_access(self, user_id: int, access: str) -> UserRecord:
        return await user_people.set_access(self._users, self._audit, user_id, access)

    async def set_notes(self, user_id: int, notes: str | None) -> UserRecord:
        return await user_people.set_notes(self._users, user_id, notes)

    async def update(self, user_id: int, changes: dict[str, Any]) -> UserRecord:
        return await user_people.update(self._users, self._audit, user_id, changes)

    async def delete_data(self, user_id: int, confirm: str) -> dict[str, int]:
        return await user_people.delete_data(self._users, self._audit, user_id, confirm)
