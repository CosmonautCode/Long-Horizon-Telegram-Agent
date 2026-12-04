"""Operator controls from the Users page: trust, feeling, lock, tracking, private DMs, unblock,
reset."""

from __future__ import annotations

from app.foundation.database_service.models import RelationshipRecord
from app.mind.relationship_service.errors import RelationshipNotFound
from app.mind.relationship_service.functions import score as rel_score
from app.mind.relationship_service.functions import track as rel_track
from app.mind.relationship_service.models.deps import RelationshipDeps

__all__ = [
    "reset",
    "set_enabled",
    "set_locked",
    "set_private_dms",
    "set_trust",
    "unblock",
]


async def _existing(deps: RelationshipDeps, user_id: int) -> RelationshipRecord:
    rel = await deps.repo.get(user_id)
    if rel is None:
        raise RelationshipNotFound(f"no relationship with user {user_id} yet")
    return rel


async def set_trust(
    deps: RelationshipDeps,
    user_id: int,
    trust: int,
    reason: str | None,
    feeling: int | None = None,
) -> RelationshipRecord:
    """Set trust (and optionally feeling) by hand. ``ValueError`` outside the ranges."""
    if not 0 <= trust <= 100:
        raise ValueError("trust must be 0 to 100")
    if feeling is not None and not -100 <= feeling <= 100:
        raise ValueError("feeling must be -100 to 100")
    rel = await deps.repo.ensure(user_id)
    return await rel_track.apply_trust(
        deps, rel, trust, kind="operator", reason=(reason or "set by the operator").strip(),
        feeling=feeling,
    )  # fmt: skip


async def set_private_dms(deps: RelationshipDeps, user_id: int, on: bool) -> RelationshipRecord:
    """Keep this person's DMs private: facts are used, the conversation is never retold."""
    await deps.repo.ensure(user_id)
    rel = await deps.repo.update(user_id, private_dms=on)
    await deps.audit.add("relationship.private_dms", target_type="user", target_id=user_id,
                         detail={"enabled": on})  # fmt: skip
    return rel


async def unblock(deps: RelationshipDeps, user_id: int) -> RelationshipRecord:
    """Lift an automatic block. Trust is unchanged; a new move into dangerous blocks again."""
    rel = await _existing(deps, user_id)
    await deps.users.set_access(user_id, "default")
    await deps.audit.add("relationship.unblocked", target_type="user", target_id=user_id)
    return rel


async def set_locked(deps: RelationshipDeps, user_id: int, locked: bool) -> RelationshipRecord:
    await _existing(deps, user_id)
    rel = await deps.repo.update(user_id, locked=locked)
    await deps.audit.add("relationship.lock", target_type="user", target_id=user_id,
                         detail={"locked": locked})  # fmt: skip
    return rel


async def set_enabled(deps: RelationshipDeps, user_id: int, enabled: bool) -> RelationshipRecord:
    rel = await deps.repo.ensure(user_id)
    rel = await deps.repo.update(user_id, enabled=enabled)
    await deps.audit.add("relationship.enabled", target_type="user", target_id=user_id,
                         detail={"enabled": enabled})  # fmt: skip
    return rel


async def reset(deps: RelationshipDeps, user_id: int) -> RelationshipRecord:
    """Back to a new relationship: stranger, neutral, no notes. The history is kept."""
    rel = await _existing(deps, user_id)
    fresh = await deps.repo.update(
        user_id, trust=rel_score.NEW_TRUST, sentiment=0.0, level="stranger", notes_json=None,
        messages_since_review=0, locked=False, feeling=0, opinion=None, label=None,
        label_reason=None,
    )  # fmt: skip
    await deps.repo.add_event(
        user_id=user_id, kind="reset", trust_before=rel.trust, trust_after=fresh.trust,
        level_before=rel.level, level_after=fresh.level, reason="reset by the operator",
    )  # fmt: skip
    await deps.audit.add("relationship.reset", target_type="user", target_id=user_id)
    return fresh
