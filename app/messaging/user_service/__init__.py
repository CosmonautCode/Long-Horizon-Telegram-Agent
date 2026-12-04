"""Composition root for the user domain."""

from __future__ import annotations

from app.foundation.database_service import get_audit_repository, get_user_repository
from app.messaging.user_service.service import UserManager

__all__ = ["get_user_manager"]


def get_user_manager() -> UserManager:
    return UserManager(users=get_user_repository(), audit=get_audit_repository())
