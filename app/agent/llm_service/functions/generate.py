"""Produce one reply: limiter slot, cancellable streaming run, reasoning and usage.

A 429 makes the limiter pause every new request (``limiter.backoff``). The run is
then tried again, at most ``RATE_LIMIT_ATTEMPTS`` times in all, but only when the
model streamed nothing yet: a run that already called a tool is never repeated,
so a tool's action (a saved memory, a poll) cannot happen twice.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence

from pydantic_ai import Tool
from pydantic_ai.exceptions import AgentRunError, ModelAPIError, UserError
from pydantic_ai.messages import ModelResponse

from app.agent.llm_service.errors import LlmGenerationError, LlmRateLimitedError
from app.agent.llm_service.functions import agent as llm_agent
from app.agent.llm_service.functions import client as llm_client
from app.agent.llm_service.functions import errors as llm_errors
from app.agent.llm_service.functions import history as llm_history
from app.agent.llm_service.functions import inflight as llm_inflight
from app.agent.llm_service.functions import instructions as llm_instructions
from app.agent.llm_service.functions import limiter as llm_limiter
from app.agent.llm_service.functions import settings as llm_settings
from app.agent.llm_service.functions import stream as llm_stream
from app.agent.llm_service.functions import style as llm_style
from app.agent.llm_service.functions import toolcalls as llm_toolcalls
from app.agent.llm_service.models.generation import (
    DeltaCallback,
    GenerationRequest,
    GenerationResult,
)

__all__ = ["RATE_LIMIT_ATTEMPTS", "generate"]

logger = logging.getLogger(__name__)
RATE_LIMIT_ATTEMPTS = 3


async def _run(agent, request, history, instructions, trace, key, on_event):
    """One model run in a limiter slot. Provider errors become ``LlmError`` subclasses."""
    async with llm_limiter.slot():
        run = agent.run(
            request.user_text,
            message_history=history,
            instructions=instructions,
            model_settings=llm_settings.to_model_settings(request.prompt.sampling),
            event_stream_handler=llm_stream.make_handler(trace, on_event),
            deps=request.tool_run,
        )
        try:
            return await llm_inflight.run(key, run)
        except ModelAPIError as err:
            mapped, state = llm_errors.map_provider_error(err)
            if state is not None:
                llm_client.set_state(state, str(err))
            raise mapped from err
        except (AgentRunError, UserError) as err:
            raise LlmGenerationError(f"{type(err).__name__}: {err}") from err


async def generate(
    request: GenerationRequest,
    tools: Sequence[Tool],
    *,
    key: str | None = None,
    on_event: DeltaCallback | None = None,
) -> GenerationResult:
    """One reply. Raises an ``LlmError`` subclass on failure, ``LlmCancelled`` on cancel."""
    offered = tuple(tools) if request.use_tools else ()
    agent = llm_agent.get_agent(offered)
    history = llm_history.rebuild(request.history_json)
    composed = llm_instructions.compose_layers(request.prompt, request.layers, offered)
    instructions = composed.text
    attempts = RATE_LIMIT_ATTEMPTS if request.retry_rate_limit else 1
    for attempt in range(1, attempts + 1):
        trace = llm_stream.StreamTrace()
        try:
            result = await _run(agent, request, history, instructions, trace, key, on_event)
            break
        except LlmRateLimitedError:
            pause = llm_limiter.backoff()
            if attempt == attempts or trace.events:
                raise
            logger.warning("Rate limited; trying again in %.0f s (attempt %s)", pause, attempt)
    llm_limiter.recovered()
    llm_client.set_state("ready")
    new_messages = result.new_messages()
    text, tagged_reasoning = llm_stream.split_think_tags(str(result.output))
    text = llm_style.humanize(text)
    last = next((m for m in reversed(new_messages) if isinstance(m, ModelResponse)), None)
    usage = result.usage
    return GenerationResult(
        output_text=text,
        history_json=llm_history.dump_turn(new_messages),
        prompt_tokens=usage.input_tokens or None,
        completion_tokens=usage.output_tokens or None,
        reasoning_text=llm_history.reasoning_of(new_messages) or tagged_reasoning,
        first_token_ms=trace.first_token_ms,
        request_id=last.provider_response_id if last else None,
        model=last.model_name if last else llm_client.model_id(),
        instructions_text=instructions,
        tool_calls=llm_toolcalls.tool_calls_of(new_messages),
        layers=tuple(composed.layers),
    )
