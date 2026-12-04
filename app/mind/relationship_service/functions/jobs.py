"""What the worker does with each job, and the periodic fade. Expected errors are logged here."""

from __future__ import annotations

import logging

from app.agent.llm_service.service import LlmError
from app.foundation.database_service.errors import DatabaseError
from app.mind.relationship_service.errors import RelationshipError
from app.mind.relationship_service.functions import options as rel_options
from app.mind.relationship_service.functions import track as rel_track
from app.mind.relationship_service.functions import worker as rel_worker
from app.mind.relationship_service.models.deps import RelationshipDeps

__all__ = ["decay", "handle"]

logger = logging.getLogger(__name__)
_EXPECTED = (RelationshipError, LlmError, DatabaseError)


def _model_free(deps: RelationshipDeps) -> bool:
    """Reviews wait while replies use every slot or the provider asked us to slow down.
    A skipped review runs after a later message, because the message count stays high."""
    if deps.llm is None:
        return False
    usage = deps.llm.limiter_usage()
    return usage["in_use"] < usage["capacity"] and not usage.get("cooldown_s")


async def handle(job: rel_worker.Job, deps: RelationshipDeps) -> None:
    try:
        if job.kind == "observe":
            due = await rel_track.observe(deps, job.message_id, job.user_id, job.text or "")
            per_hour = rel_options.store.get(rel_options.TOOL, "reviews_per_hour")
            if due and _model_free(deps) and rel_worker.allow_review(per_hour):
                rel_worker.submit(rel_worker.Job(kind="review", user_id=job.user_id))
        elif job.kind == "review" and _model_free(deps):
            await rel_track.run_review(deps, job.user_id)
    except _EXPECTED as err:
        logger.warning("Relationship %s for user %s failed: %s", job.kind, job.user_id, err)


async def decay(deps: RelationshipDeps) -> None:
    try:
        faded = await rel_track.decay_silent(deps)
    except DatabaseError as err:
        logger.warning("Relationship fade failed: %s", err)
        return
    if faded:
        logger.info("Faded %s silent relationships", faded)
