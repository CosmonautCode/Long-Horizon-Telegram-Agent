"""Rebuild the model's message history from stored turns.

Each turn stores the messages it added (``new_messages``) as JSON, with the
reasoning parts removed: replaying them costs tokens, and the reasoning is
kept on the turn row instead. Joining whole turns keeps every tool call next
to its result.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import replace

from pydantic import ValidationError
from pydantic_ai.messages import (
    ModelMessage,
    ModelMessagesTypeAdapter,
    ModelRequest,
    ModelResponse,
    TextPart,
    ThinkingPart,
    UserPromptPart,
)

__all__ = ["dump_exchange", "dump_turn", "rebuild", "reasoning_of", "strip_thinking"]

logger = logging.getLogger(__name__)


def rebuild(turn_history_json: Sequence[str]) -> list[ModelMessage]:
    """Concatenate the stored turns, oldest first. A turn that fails to parse is skipped."""
    messages: list[ModelMessage] = []
    for raw in turn_history_json:
        try:
            messages.extend(ModelMessagesTypeAdapter.validate_json(raw))
        except ValidationError as err:
            logger.warning("Skipping a stored turn whose history does not parse: %s", err)
    return messages


def strip_thinking(messages: Sequence[ModelMessage]) -> list[ModelMessage]:
    stripped: list[ModelMessage] = []
    for message in messages:
        if isinstance(message, ModelResponse):
            parts = [p for p in message.parts if not isinstance(p, ThinkingPart)]
            message = replace(message, parts=parts)
        stripped.append(message)
    return stripped


def reasoning_of(messages: Sequence[ModelMessage]) -> str | None:
    texts = [
        part.content
        for message in messages
        if isinstance(message, ModelResponse)
        for part in message.parts
        if isinstance(part, ThinkingPart) and part.content
    ]
    return "\n\n".join(texts) or None


def dump_turn(new_messages: Sequence[ModelMessage]) -> str:
    stripped = strip_thinking(new_messages)
    return ModelMessagesTypeAdapter.dump_json(stripped).decode("utf-8")


def dump_exchange(user_texts: Sequence[str], reply_text: str) -> str:
    """A turn written by a person: the waiting user messages, then the operator's reply."""
    messages: list[ModelMessage] = []
    if user_texts:
        messages.append(ModelRequest(parts=[UserPromptPart(content=t) for t in user_texts]))
    messages.append(ModelResponse(parts=[TextPart(content=reply_text)]))
    return dump_turn(messages)
