"""The tool calls a run made, each paired with the answer the tool gave."""

from __future__ import annotations

from collections.abc import Sequence

from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    RetryPromptPart,
    ToolCallPart,
    ToolReturnPart,
)

from app.foundation.database_service.models import ToolCallRecord

__all__ = ["tool_calls_of"]

_RESULT_CHARS = 2000


def _answers(messages: Sequence[ModelMessage]) -> dict[str, tuple[str, str]]:
    """``tool_call_id → (outcome, text)`` from the tool returns and retry prompts."""
    found: dict[str, tuple[str, str]] = {}
    for message in messages:
        if not isinstance(message, ModelRequest):
            continue
        for part in message.parts:
            if isinstance(part, ToolReturnPart):
                outcome = "retried" if part.outcome == "retried" else "success"
                found[part.tool_call_id] = (outcome, part.model_response_str())
            elif isinstance(part, RetryPromptPart) and part.tool_name:
                found[part.tool_call_id] = ("retried", part.model_response())
    return found


def tool_calls_of(messages: Sequence[ModelMessage]) -> tuple[ToolCallRecord, ...]:
    answers = _answers(messages)
    calls = []
    for message in messages:
        if not isinstance(message, ModelResponse):
            continue
        for part in message.parts:
            if not isinstance(part, ToolCallPart):
                continue
            outcome, text = answers.get(part.tool_call_id, ("no_result", None))
            calls.append(
                ToolCallRecord(
                    tool_name=part.tool_name,
                    tool_call_id=part.tool_call_id,
                    args_json=part.args_as_json_str(),
                    result_text=text[:_RESULT_CHARS] if text else None,
                    outcome=outcome,
                )
            )
    return tuple(calls)
