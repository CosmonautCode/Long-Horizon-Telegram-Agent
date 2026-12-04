"""Composition root for social memory."""

from __future__ import annotations

from app.foundation.database_service import (
    get_alias_repository,
    get_audit_repository,
    get_diary_repository,
    get_person_link_repository,
    get_relationship_query_repository,
    get_settings_repository,
    get_soul_repository,
    get_todo_repository,
)
from app.mind.memory_service import get_memory_manager
from app.mind.relationship_service import get_relationship_manager
from app.mind.social_service.functions import worker as _worker
from app.mind.social_service.models.deps import SocialDeps
from app.mind.social_service.service import SocialManager

__all__ = ["configure", "get_social_manager"]


def configure(*, timezone: str) -> None:
    """The time zone that decides what "a day" is for the diary."""
    _worker.configure(timezone)


def get_social_manager() -> SocialManager:
    deps = SocialDeps(
        soul=get_soul_repository(),
        diary=get_diary_repository(),
        aliases=get_alias_repository(),
        todos=get_todo_repository(),
        known=get_relationship_query_repository(),
        links=get_person_link_repository(),
        settings=get_settings_repository(),
        audit=get_audit_repository(),
        memory=get_memory_manager(),
        relationships=get_relationship_manager(),
    )
    return SocialManager(deps=deps)
