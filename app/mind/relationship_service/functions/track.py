"""Change relationships: score messages, run trust reviews, fade silent ones, operator edits."""

from __future__ import annotations

import asyncio
import json
import logging

from app.foundation.common_service import creator
from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.models import RelationshipRecord
from app.mind.relationship_service.errors import SentimentUnavailable
from app.mind.relationship_service.functions import options as rel_options
from app.mind.relationship_service.functions import review as rel_review
from app.mind.relationship_service.functions import score as rel_score
from app.mind.relationship_service.functions import sentiment as rel_sentiment
from app.mind.relationship_service.models.deps import RelationshipDeps

__all__ = ["apply_trust", "decay_silent", "ensure_creator", "observe", "run_review"]

logger = logging.getLogger(__name__)

_DAY = 86_400_000
_SILENT = 30 * _DAY
_DECAY_EVERY = 7 * _DAY
_REVIEW_MESSAGES = 30
_NOTES_KEPT = 3


def _option(key: str) -> int:
    return rel_options.store.get(rel_options.TOOL, key)


async def observe(deps: RelationshipDeps, message_id: int, user_id: int, text: str) -> bool:
    """Score one message and count it. ``True`` when a trust review is due."""
    if not _option("tracking"):
        return False
    rel = await deps.repo.ensure(user_id)
    if not rel.enabled:
        return False
    interactions = rel.interactions + 1
    fields: dict[str, object] = {
        "messages_since_review": rel.messages_since_review + 1,
        "last_message_at": now_ms(),
        "interactions": interactions,
    }
    if interactions % 10 == 0 and not rel.locked:  # their mood slowly pulls his feeling
        fields["feeling"] = max(-100, min(100, rel.feeling + rel_score.mood_nudge(rel.sentiment)))
    try:
        value = await asyncio.to_thread(rel_sentiment.score, text)
    except SentimentUnavailable as err:
        logger.warning("Sentiment skipped: %s", err)
    else:
        await deps.repo.add_sentiment(message_id, user_id, value, rel_sentiment.label_of(value))
        fields["sentiment"] = rel_score.moved_sentiment(rel.sentiment, value)
        fields["scored_messages"] = rel.scored_messages + 1
    rel = await deps.repo.update(user_id, **fields)
    return not rel.locked and rel.messages_since_review >= _option("review_every")


async def _changed_today(deps: RelationshipDeps, user_id: int, now: int) -> tuple[int, int]:
    """Trust and feeling changed by reviews in the last 24 hours."""
    events = await deps.repo.events(user_id=user_id, since=now - _DAY, limit=100)
    reviews = [e for e in events if e["kind"] == "review"]
    trust = sum(e["trust_after"] - e["trust_before"] for e in reviews)
    feeling = sum((e["feeling_after"] or 0) - (e["feeling_before"] or 0) for e in reviews)
    return trust, feeling


async def _block(deps: RelationshipDeps, user_id: int, trust: int) -> None:
    """Moving into dangerous blocks the person. Unblocking is the operator's decision."""
    await deps.users.set_access(user_id, "blocked")
    await deps.audit.add(
        "relationship.blocked", target_type="user", target_id=user_id, detail={"trust": trust}
    )


async def apply_trust(
    deps: RelationshipDeps,
    rel: RelationshipRecord,
    trust: int,
    *,
    kind: str,
    reason: str | None,
    signals: tuple[str, ...] = (),
    extra: dict[str, object] | None = None,
    feeling: int | None = None,
    opinion: str | None = None,
) -> RelationshipRecord:
    """Store new trust (and feeling, opinion) with the level, a history event and an audit
    entry. A move into dangerous blocks the person. The creator's trust never goes below
    ``creator.CREATOR_TRUST``, so the creator is never blocked."""
    trust = max(0, min(100, trust))
    if creator.is_creator(rel.user_id):
        trust = max(trust, creator.CREATOR_TRUST)
    feeling = rel.feeling if feeling is None else max(-100, min(100, feeling))
    level = rel_score.level_for(trust, rel.level)
    if creator.is_creator(rel.user_id):
        level = "trusted"  # no margin wait: the creator is always trusted
    notes = ([reason] + rel.notes)[:_NOTES_KEPT] if reason and trust != rel.trust else rel.notes
    fields: dict[str, object] = {"trust": trust, "level": level, "feeling": feeling,
                                 "notes_json": json.dumps(notes), **(extra or {})}  # fmt: skip
    if opinion:
        fields["opinion"] = opinion
    updated = await deps.repo.update(rel.user_id, **fields)
    await deps.repo.add_event(
        user_id=rel.user_id, kind=kind, trust_before=rel.trust, trust_after=trust,
        level_before=rel.level, level_after=level, sentiment=rel.sentiment, reason=reason,
        signals=list(signals), feeling_before=rel.feeling, feeling_after=feeling, opinion=opinion,
    )  # fmt: skip
    if trust != rel.trust or level != rel.level or feeling != rel.feeling:
        detail = {"from": rel.trust, "to": trust, "level": level, "feeling": feeling,
                  "kind": kind, "reason": reason}  # fmt: skip
        await deps.audit.add(
            "relationship.change", target_type="user", target_id=rel.user_id, detail=detail
        )
    if level == rel_score.BLOCK_LEVEL and rel.level != rel_score.BLOCK_LEVEL:
        await _block(deps, rel.user_id, trust)
    return updated


async def run_review(deps: RelationshipDeps, user_id: int) -> RelationshipRecord | None:
    """Ask the model about the messages since the last review, then apply the capped change."""
    rel = await deps.repo.get(user_id)
    if rel is None or rel.locked or not rel.enabled:
        return None
    now = now_ms()
    messages = await deps.repo.recent_texts(user_id, rel.last_review_at or 0, _REVIEW_MESSAGES)
    done = {"messages_since_review": 0, "last_review_at": now}
    if not messages:
        return await deps.repo.update(user_id, **done)
    user = await deps.users.get(user_id)
    name = (user.first_name or user.username or "someone") if user else "someone"
    text = rel_review.build_text(
        name, rel.trust, rel.level, messages, rel.feeling, rel.opinion or ""
    )
    result = await rel_review.ask(deps.llm, text)
    trust_today, feeling_today = await _changed_today(deps, user_id, now)
    delta = rel_score.allowed_delta(result.trust_delta, trust_today)
    feeling = rel.feeling + rel_score.allowed_feeling(result.feeling_delta, feeling_today)
    return await apply_trust(
        deps, rel, rel.trust + delta, kind="review", reason=result.reason,
        signals=result.signals, extra=done, feeling=feeling, opinion=result.opinion,
    )  # fmt: skip


async def decay_silent(deps: RelationshipDeps) -> int:
    """One fade step for each relationship silent for 30 days and not faded this week."""
    if not _option("decay"):
        return 0
    now = now_ms()
    faded = 0
    for rel in await deps.repo.stale(now - _SILENT, now - _DECAY_EVERY):
        trust = rel_score.decay_step(rel.trust)
        extra = {"last_decay_at": now}
        if trust == rel.trust:
            await deps.repo.update(rel.user_id, **extra)
            continue
        await apply_trust(deps, rel, trust, kind="decay", reason="no contact for a while",
                          extra=extra)  # fmt: skip
        faded += 1
    return faded


async def ensure_creator(deps: RelationshipDeps) -> RelationshipRecord | None:
    """Raise the creator to the trust floor (start-up). ``None`` when no creator is set or they
    have never talked to Yeena."""
    user_id = creator.creator_id()
    if user_id is None or await deps.users.get(user_id) is None:
        return None
    rel = await deps.repo.ensure(user_id)
    if rel.trust >= creator.CREATOR_TRUST and rel.level == "trusted":
        return rel
    return await apply_trust(deps, rel, creator.CREATOR_TRUST, kind="operator",
                             reason="your creator")  # fmt: skip
