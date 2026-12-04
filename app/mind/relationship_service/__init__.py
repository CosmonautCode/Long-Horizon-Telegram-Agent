"""Composition root for relationships."""

from __future__ import annotations

from app.foundation.database_service import (
    get_audit_repository,
    get_chat_people_repository,
    get_relationship_repository,
    get_settings_repository,
    get_user_repository,
)
from app.mind.relationship_service.functions import sentiment as _sentiment
from app.mind.relationship_service.models.deps import RelationshipDeps
from app.mind.relationship_service.service import RelationshipManager

__all__ = ["configure", "get_relationship_manager"]


def configure(*, sentiment_model: str) -> None:
    _sentiment.configure(sentiment_model)


def get_relationship_manager() -> RelationshipManager:
    deps = RelationshipDeps(
        repo=get_relationship_repository(),
        users=get_user_repository(),
        people=get_chat_people_repository(),
        settings=get_settings_repository(),
        audit=get_audit_repository(),
    )
    return RelationshipManager(deps=deps)
