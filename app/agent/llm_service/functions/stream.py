"""Turn the model's streamed events into reasoning/text deltas for a callback.

The callback gets ``("reasoning", delta)`` or ``("text", delta)``. The time of
the first delta is kept for the time-to-first-token metric.
"""

from __future__ import annotations

import re
from collections.abc import AsyncIterable
from dataclasses import dataclass, field

from pydantic_ai import RunContext
from pydantic_ai.messages import (
    AgentStreamEvent,
    PartDeltaEvent,
    PartStartEvent,
    TextPart,
    TextPartDelta,
    ThinkingPart,
    ThinkingPartDelta,
)

from app.agent.llm_service.models.generation import DeltaCallback
from app.foundation.common_service.clock import now_ms

__all__ = ["DeltaCallback", "StreamTrace", "make_handler", "split_think_tags"]

_THINK = re.compile(r"<think>(.*?)</think>", re.DOTALL)


@dataclass
class StreamTrace:
    """``events`` counts every streamed event, tool calls included. Zero means the model
    produced nothing yet, so the run can be retried without repeating a tool's action."""

    started_at: int = field(default_factory=now_ms)
    first_token_at: int | None = None
    events: int = 0

    @property
    def first_token_ms(self) -> int | None:
        return None if self.first_token_at is None else self.first_token_at - self.started_at


def _delta(event: AgentStreamEvent) -> tuple[str, str] | None:
    if isinstance(event, PartStartEvent):
        part = event.part
        if isinstance(part, ThinkingPart):
            return "reasoning", part.content
        if isinstance(part, TextPart):
            return "text", part.content
    elif isinstance(event, PartDeltaEvent):
        delta = event.delta
        if isinstance(delta, ThinkingPartDelta) and delta.content_delta:
            return "reasoning", delta.content_delta
        if isinstance(delta, TextPartDelta):
            return "text", delta.content_delta
    return None


def make_handler(trace: StreamTrace, on_event: DeltaCallback | None):
    async def handle(ctx: RunContext, events: AsyncIterable[AgentStreamEvent]) -> None:
        async for event in events:
            trace.events += 1
            found = _delta(event)
            if found is None or not found[1]:
                continue
            if trace.first_token_at is None:
                trace.first_token_at = now_ms()
            if on_event is not None:
                await on_event(*found)

    return handle


def split_think_tags(text: str) -> tuple[str, str | None]:
    """Guard: move ``<think>…</think>`` blocks out of the reply text."""
    found = _THINK.findall(text)
    if not found:
        return text.strip(), None
    return _THINK.sub("", text).strip(), "\n".join(part.strip() for part in found)
