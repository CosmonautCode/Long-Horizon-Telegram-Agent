"""Record how a turn ended: succeeded, failed or cancelled, with events for each."""

from __future__ import annotations

import logging

from app.agent.llm_service.models import GenerationResult
from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.models import MessageRecord, TurnRecord
from app.messaging.conversation_service.models.deps import ReplyDeps

__all__ = ["record_cancelled", "record_failed", "record_succeeded", "topics"]

logger = logging.getLogger(__name__)


def topics(chat_id: int) -> tuple[str, ...]:
    return (f"chat:{chat_id}",)


async def record_failed(
    deps: ReplyDeps, turn: TurnRecord, trigger: MessageRecord, err: Exception
) -> None:
    logger.warning("Turn %s in chat %s failed: %s", turn.id, turn.chat_id, err)
    failed = await deps.turns.mark_failed(
        turn.id, error_type=type(err).__name__, error_message=str(err), finished_at=now_ms()
    )
    message = await deps.messages.update_status(trigger.id, status="failed", turn_id=turn.id)
    deps.events.publish("turn.failed", failed.model_dump(), topics(turn.chat_id))
    deps.events.publish("message.updated", message.model_dump(), topics(turn.chat_id))


async def record_cancelled(deps: ReplyDeps, turn: TurnRecord, trigger: MessageRecord) -> None:
    cancelled = await deps.turns.mark_cancelled(turn.id, finished_at=now_ms())
    message = await deps.messages.update_status(
        trigger.id, status="ignored", ignore_reason="cancelled", turn_id=turn.id
    )
    deps.events.publish("turn.cancelled", cancelled.model_dump(), topics(turn.chat_id))
    deps.events.publish("message.updated", message.model_dump(), topics(turn.chat_id))


async def _record_tool_calls(deps: ReplyDeps, turn: TurnRecord, result: GenerationResult) -> None:
    """One ``tool_calls`` row and one audit entry per call the model made."""
    if not result.tool_calls:
        return
    at = turn.finished_at or now_ms()
    await deps.tool_calls.add(turn.id, turn.chat_id, result.tool_calls, called_at=at)
    for call in result.tool_calls:
        detail = {
            "tool": call.tool_name,
            "args": call.args_json,
            "outcome": call.outcome,
            "chat_id": turn.chat_id,
        }
        await deps.audit.add("tool.call", target_type="turn", target_id=turn.id, detail=detail)


async def record_succeeded(
    deps: ReplyDeps, turn: TurnRecord, trigger: MessageRecord, result: GenerationResult
) -> None:
    done = await deps.turns.mark_succeeded(
        turn.id,
        output_text=result.output_text,
        history_json=result.history_json,
        prompt_tokens=result.prompt_tokens,
        completion_tokens=result.completion_tokens,
        finished_at=now_ms(),
        reasoning_text=result.reasoning_text,
        provider=result.provider,
        model=result.model,
        first_token_ms=result.first_token_ms,
        request_id=result.request_id,
        instructions_text=result.instructions_text,
    )
    await _record_tool_calls(deps, done, result)
    answered = await deps.messages.update_status(trigger.id, status="answered", turn_id=turn.id)
    deps.events.publish("turn.completed", done.model_dump(), topics(turn.chat_id))
    deps.events.publish("message.updated", answered.model_dump(), topics(turn.chat_id))
