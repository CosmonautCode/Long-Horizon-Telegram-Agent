"""Cancel a running turn, and clean up turns left unfinished by a stop or crash."""

from __future__ import annotations

from app.foundation.common_service.clock import now_ms
from app.messaging.conversation_service.models.deps import ReplyDeps

__all__ = ["cancel_turn", "fail_unfinished"]


async def cancel_turn(deps: ReplyDeps, turn_id: int) -> bool:
    """Ask the model to stop. The reply pipeline records the turn as ``cancelled``."""
    return deps.llm.cancel(str(turn_id))


async def fail_unfinished(deps: ReplyDeps) -> int:
    return await deps.turns.fail_unfinished(finished_at=now_ms())
