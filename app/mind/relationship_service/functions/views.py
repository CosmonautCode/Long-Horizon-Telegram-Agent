"""Read views: the context for a reply, one person's detail, the list and the stats."""

from __future__ import annotations

from collections import Counter
from typing import Any

from app.foundation.common_service import creator
from app.foundation.common_service.clock import now_ms
from app.mind.relationship_service.errors import RelationshipNotFound
from app.mind.relationship_service.functions import block as rel_block
from app.mind.relationship_service.functions import guidance as rel_guidance
from app.mind.relationship_service.functions import options as rel_options
from app.mind.relationship_service.functions import score as rel_score
from app.mind.relationship_service.models.deps import RelationshipDeps

__all__ = ["detail", "listing", "reply_context", "stats"]

_DAY = 86_400_000


async def _changes(deps: RelationshipDeps, user_id: int) -> list[int]:
    events = await deps.repo.events(user_id=user_id, limit=3)
    return [e["trust_after"] - e["trust_before"] for e in reversed(events)]


async def reply_context(
    deps: RelationshipDeps, user_id: int | None, name: str | None, *, private: bool = True
) -> tuple[int | None, str | None]:
    """``(trust, instruction block)`` for the sender. ``(None, None)`` when not tracked.
    The creator always gets the creator line, even when tracking is off."""
    made_by = None
    if creator.is_creator(user_id):
        user = await deps.users.get(user_id)
        made_by = rel_block.creator_line(user.username if user else None)
    if user_id is None or not rel_options.store.get(rel_options.TOOL, "tracking"):
        return None, made_by
    rel = await deps.repo.get(user_id)
    if rel is None or not rel.enabled:
        return None, made_by
    guidance = (await rel_guidance.load(deps.settings))[rel.level]
    changes = await _changes(deps, user_id)
    block = rel_block.instruction_block(name or "them", rel, changes, guidance)
    return rel.trust, "\n".join(b for b in (made_by, block) if b)


async def listing(deps: RelationshipDeps) -> list[dict[str, Any]]:
    rows = await deps.repo.list()
    for row in rows:
        row["trend"] = rel_score.trend_word(await _changes(deps, row["user_id"]))
    return rows


async def detail(deps: RelationshipDeps, user_id: int, days: int = 90) -> dict[str, Any]:
    rel = await deps.repo.get(user_id)
    if rel is None:
        raise RelationshipNotFound(f"no relationship with user {user_id} yet")
    since = now_ms() - days * _DAY
    return {
        "relationship": {
            **rel.model_dump(),
            "notes": rel.notes,
            "feeling_word": rel_score.feeling_word(rel.feeling),
            "mood_word": rel_score.sentiment_word(rel.sentiment),
        },
        "events": await deps.repo.events(user_id=user_id, limit=200),
        "sentiment": await deps.repo.sentiment_since(user_id, since),
        "trend": rel_score.trend_word(await _changes(deps, user_id)),
        "levels": [{"name": name, "from": low} for name, low in rel_score.LEVELS],
    }


async def stats(deps: RelationshipDeps, days: int) -> dict[str, Any]:
    """People per level, trust changes per day, and who moved most in the window."""
    since = now_ms() - days * _DAY
    rows = await deps.repo.list()
    events = [e for e in await deps.repo.events(since=since, limit=10_000) if e["kind"] != "reset"]
    per_day: Counter[int] = Counter()
    moved: Counter[int] = Counter()
    for event in events:
        per_day[event["created_at"] - event["created_at"] % _DAY] += 1
        moved[event["user_id"]] += event["trust_after"] - event["trust_before"]
    names = {r["user_id"]: r["first_name"] or r["username"] or str(r["user_id"]) for r in rows}
    ranked = [{"user_id": u, "name": names.get(u, str(u)), "change": c} for u, c in moved.items()]
    ranked.sort(key=lambda r: r["change"])
    return {
        "levels": dict(Counter(r["level"] for r in rows)),
        "people": len(rows),
        "mean_trust": round(sum(r["trust"] for r in rows) / len(rows), 1) if rows else None,
        "mean_feeling": round(sum(r["feeling"] for r in rows) / len(rows), 1) if rows else None,
        "feelings": dict(Counter(rel_score.feeling_word(r["feeling"]) for r in rows)),
        "changes_per_day": [{"day": d, "changes": n} for d, n in sorted(per_day.items())],
        "most_improved": [r for r in reversed(ranked) if r["change"] > 0][:10],
        "most_declined": [r for r in ranked if r["change"] < 0][:10],
    }
