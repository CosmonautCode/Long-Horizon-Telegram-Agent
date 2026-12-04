"""Input and output of one reply generation, and the provider state."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from pydantic import BaseModel, ConfigDict

from app.agent.prompt_service.models.prompt import ActivePrompt
from app.foundation.common_service.models.prompt_layers import LayerView, PromptLayers
from app.foundation.common_service.models.tools import ToolRun
from app.foundation.database_service.models import ToolCallRecord

__all__ = ["DeltaCallback", "GenerationRequest", "GenerationResult", "ModelState"]

DeltaCallback = Callable[[str, str], Awaitable[None]]
"""Receives ``("reasoning" | "text", delta)`` while a reply streams."""


class GenerationRequest(BaseModel):
    """Everything the model needs for one reply. Transport-free.

    ``tool_run`` is passed to tools as run deps: who and where the reply is for. It is
    ``None`` for playground and insight runs. ``layers`` are the prompt layers besides the
    persona and the tools (plan 05).
    """

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    user_text: str
    prompt: ActivePrompt
    history_json: tuple[str, ...] = ()
    layers: PromptLayers = PromptLayers()
    use_tools: bool = True
    tool_run: ToolRun | None = None
    retry_rate_limit: bool = True  # False for background work: give the slot back at once


class GenerationResult(BaseModel):
    """The reply and what is stored on the turn. ``reasoning_text`` never goes to Telegram."""

    model_config = ConfigDict(frozen=True)

    output_text: str
    history_json: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    reasoning_text: str | None = None
    first_token_ms: int | None = None
    request_id: str | None = None
    provider: str = "nvidia"
    model: str | None = None
    instructions_text: str | None = None
    tool_calls: tuple[ToolCallRecord, ...] = ()
    layers: tuple[LayerView, ...] = ()


class ModelState(BaseModel):
    """Provider state: ``unconfigured``, ``unknown``, ``ready``, ``auth_failed``,
    ``model_missing``, ``rate_limited`` or ``unreachable``."""

    model_config = ConfigDict(frozen=True)

    state: str
    model: str
    detail: str | None = None
    checked_at: int | None = None
