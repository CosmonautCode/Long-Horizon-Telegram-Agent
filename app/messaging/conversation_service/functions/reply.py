"""Answer one stored inbound message: create a turn, generate, store, send, publish."""

from __future__ import annotations

from app.agent.llm_service.models import GenerationRequest, GenerationResult
from app.agent.llm_service.service import LlmCancelled, LlmError, LlmRateLimitedError
from app.agent.prompt_service.models import ActivePrompt
from app.foundation.common_service.clock import now_ms
from app.foundation.common_service.models.tools import ToolRun
from app.foundation.database_service.models import ChatRecord, MessageRecord, TurnRecord
from app.messaging.conversation_service.functions import actions as conversation_actions
from app.messaging.conversation_service.functions import outbound as conversation_outbound
from app.messaging.conversation_service.functions import prompt_context as conversation_prompt
from app.messaging.conversation_service.functions import turn_outcome as conversation_outcome
from app.messaging.conversation_service.functions import typing as conversation_typing
from app.messaging.conversation_service.models.deps import ReplyDeps

__all__ = ["delta_publisher", "generate_for", "new_turn", "reply"]


def delta_publisher(deps: ReplyDeps, turn: TurnRecord):
    async def publish(kind: str, delta: str) -> None:
        deps.events.publish(
            f"turn.{kind}.delta",
            {"turn_id": turn.id, "chat_id": turn.chat_id, "delta": delta},
            conversation_outcome.topics(turn.chat_id),
        )

    return publish


async def new_turn(
    deps: ReplyDeps, trigger: MessageRecord, prompt: ActivePrompt, source: str
) -> TurnRecord:
    turn = await deps.turns.create(
        chat_id=trigger.chat_id,
        trigger_message_id=trigger.id,
        context_epoch=trigger.context_epoch,
        queued_at=now_ms(),
        settings_json=prompt.snapshot_json(),
        source=source,
        persona_version_id=prompt.persona_version_id,
        sampling_version_id=prompt.sampling_version_id,
        chat_prompt_id=prompt.chat_prompt.id if prompt.chat_prompt else None,
        nudge_text=prompt.nudge,
    )
    deps.events.publish("turn.queued", turn.model_dump(), conversation_outcome.topics(turn.chat_id))
    return turn


async def generate_for(
    deps: ReplyDeps,
    trigger: MessageRecord,
    chat: ChatRecord,
    turn: TurnRecord,
    prompt,
    actions: conversation_actions.ChatActions | None = None,
) -> GenerationResult:
    """Run the model for ``trigger`` with the chat's history, prompt layers and typing."""
    history = await deps.turns.recent_succeeded(
        trigger.chat_id, context_epoch=trigger.context_epoch, limit=prompt.sampling.history_turns
    )
    built = await conversation_prompt.build(
        deps, chat, prompt, trigger.sender_user_id, trigger.tg_message_id
    )
    running = await deps.turns.mark_running(turn.id, started_at=now_ms())
    topics = conversation_outcome.topics(turn.chat_id)
    deps.events.publish("turn.started", running.model_dump(), topics)
    request = GenerationRequest(
        user_text=trigger.model_text or trigger.text,
        prompt=prompt,
        history_json=tuple(t.history_json for t in history if t.history_json),
        layers=built.layers,
        tool_run=ToolRun(
            context=built.tool_context,
            actions=actions
            or conversation_actions.ChatActions(deps, turn.id, trigger.model_text or trigger.text),
        ),
    )
    async with conversation_typing.keep_typing(deps.telegram, trigger.chat_id):
        return await deps.llm.generate(
            request, key=str(turn.id), on_event=delta_publisher(deps, turn)
        )


async def reply(
    trigger: MessageRecord, chat: ChatRecord, reply_to_tg: int | None, deps: ReplyDeps
) -> MessageRecord | None:
    """The stored bot reply. ``None`` when generation failed or was cancelled."""
    prompt = await deps.prompts.active(chat)
    turn = await new_turn(deps, trigger, prompt, "telegram")
    try:
        actions = conversation_actions.ChatActions(
            deps, turn.id, trigger.model_text or trigger.text
        )
        result = await generate_for(deps, trigger, chat, turn, prompt, actions)
    except LlmCancelled:
        await conversation_outcome.record_cancelled(deps, turn, trigger)
        return None
    except LlmRateLimitedError as err:
        await conversation_outcome.record_failed(deps, turn, trigger, err)
        return await conversation_outbound.send_and_store(
            chat_id=trigger.chat_id,
            text=deps.busy_reply,
            reply_to_tg=reply_to_tg,
            turn_id=turn.id,
            deps=deps,
            origin="system",
        )
    except LlmError as err:
        await conversation_outcome.record_failed(deps, turn, trigger, err)
        return None
    await conversation_outcome.record_succeeded(deps, turn, trigger, result)
    if prompt.nudge:
        await deps.prompts.clear_nudge(chat.id)
    if not result.output_text.strip():
        return None  # he answered with a sticker, dice or buttons only
    return await conversation_outbound.send_and_store(
        chat_id=trigger.chat_id,
        text=result.output_text,
        quote=actions.quote if reply_to_tg else None,
        reply_to_tg=reply_to_tg,
        turn_id=turn.id,
        deps=deps,
    )
