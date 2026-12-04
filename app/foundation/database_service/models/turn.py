"""Row model for ``turns``."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

__all__ = ["TurnRecord", "TurnStatus"]

TurnStatus = Literal["queued", "running", "succeeded", "failed", "cancelled"]


class TurnRecord(BaseModel):
    """One reply attempt by the model."""

    model_config = ConfigDict(frozen=True)

    id: int
    chat_id: int
    trigger_message_id: int | None = None
    status: TurnStatus
    context_epoch: int
    queued_at: int
    started_at: int | None = None
    finished_at: int | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    output_text: str | None = None
    history_json: str | None = None
    error_type: str | None = None
    error_message: str | None = None
    settings_json: str
    reasoning_text: str | None = None
    provider: str | None = None
    model: str | None = None
    first_token_ms: int | None = None
    request_id: str | None = None
    source: str = "telegram"
    persona_version_id: int | None = None
    sampling_version_id: int | None = None
    chat_prompt_id: int | None = None
    nudge_text: str | None = None
    instructions_text: str | None = None
