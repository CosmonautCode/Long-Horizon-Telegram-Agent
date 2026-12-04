"""AI drafts for the operator: generate a reply that is shown, not sent.

A draft turn has no ``history_json``, so it never enters the model history. When
the operator sends the (edited) draft, ``operator.send_as_bot`` stores it.
"""

from __future__ import annotations

from app.agent.llm_service.service import LlmCancelled, LlmError
from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.models import TurnRecord
from app.messaging.conversation_service.errors import ChatNotFound
from app.messaging.conversation_service.functions import reply as conversation_reply
from app.messaging.conversation_service.functions import turn_outcome as conversation_outcome
from app.messaging.conversation_service.models.deps import ReplyDeps

__all__ = ["draft_reply"]


async def draft_reply(
    deps: ReplyDeps, chat_id: int, *, trigger_message_id: int | None = None
) -> TurnRecord:
    """Draft an answer to ``trigger_message_id`` (default: the latest user message)."""
    chat = await deps.chats.get(chat_id)
    if chat is None:
        raise ChatNotFound(chat_id)
    trigger = (
        await deps.messages.get(trigger_message_id)
        if trigger_message_id
        else await deps.queries.latest_inbound(chat_id)
    )
    if trigger is None or trigger.chat_id != chat_id:
        raise ChatNotFound(chat_id)
    prompt = await deps.prompts.active(chat)
    turn = await conversation_reply.new_turn(deps, trigger, prompt, "draft")
    topics = conversation_outcome.topics(chat_id)
    try:
        result = await conversation_reply.generate_for(deps, trigger, chat, turn, prompt)
    except LlmCancelled:
        cancelled = await deps.turns.mark_cancelled(turn.id, finished_at=now_ms())
        deps.events.publish("turn.cancelled", cancelled.model_dump(), topics)
        return cancelled
    except LlmError as err:
        failed = await deps.turns.mark_failed(
            turn.id, error_type=type(err).__name__, error_message=str(err), finished_at=now_ms()
        )
        deps.events.publish("turn.failed", failed.model_dump(), topics)
        return failed
    done = await deps.turns.mark_succeeded(
        turn.id,
        output_text=result.output_text,
        history_json=None,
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
    deps.events.publish("turn.completed", done.model_dump(), topics)
    return done
