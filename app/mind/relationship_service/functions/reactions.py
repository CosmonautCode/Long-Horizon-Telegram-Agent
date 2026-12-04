"""Reactions on Yeena's messages nudge how he feels about the person: +1 or -1, at most
``DAILY_CAP`` per person per day. Module-level state: today's count per person.
"""

from __future__ import annotations

from app.foundation.common_service.clock import now_ms
from app.mind.relationship_service.models.deps import RelationshipDeps

__all__ = ["DAILY_CAP", "NEGATIVE", "nudge", "reset", "score_of"]

DAILY_CAP = 5
NEGATIVE = frozenset({"👎", "💩", "🤮", "😡", "🤬", "🖕", "🥱", "🤡"})
_DAY = 86_400_000
_counts: dict[tuple[int, int], int] = {}


def reset() -> None:
    _counts.clear()


def score_of(emoji: str) -> int:
    """-1 for a rude or bored reaction, +1 for anything else."""
    return -1 if emoji.replace("️", "") in NEGATIVE else 1


async def nudge(deps: RelationshipDeps, user_id: int, delta: int) -> bool:
    """Move feeling by ``delta`` (±1). ``False`` when capped, locked or not tracked."""
    key = (user_id, now_ms() // _DAY)
    if _counts.get(key, 0) >= DAILY_CAP:
        return False
    rel = await deps.repo.ensure(user_id)
    if rel.locked or not rel.enabled:
        return False
    await deps.repo.update(user_id, feeling=max(-100, min(100, rel.feeling + delta)))
    _counts[key] = _counts.get(key, 0) + 1
    return True
