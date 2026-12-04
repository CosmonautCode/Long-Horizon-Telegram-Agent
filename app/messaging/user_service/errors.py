"""Typed errors for the user domain."""

from __future__ import annotations

__all__ = ["ConfirmationMismatch", "UserNotFound", "UserServiceError"]


class UserServiceError(Exception):
    """Base error for the user domain."""


class UserNotFound(UserServiceError):
    """No Telegram user has this id. The API maps it to 404."""

    def __init__(self, user_id: int):
        super().__init__(f"user {user_id} not found")
        self.user_id = user_id


class ConfirmationMismatch(UserServiceError):
    """A destructive action needs the typed confirmation to match. The API maps it to 422."""
