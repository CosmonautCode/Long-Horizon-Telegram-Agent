"""Persona, sampling, per-chat prompt and the effective prompt used to build a reply."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

__all__ = ["ActivePrompt", "ChatPrompt", "Persona", "Sampling"]


class Persona(BaseModel):
    """The bot's system prompt."""

    model_config = ConfigDict(frozen=True)

    name: str = Field(min_length=1, max_length=80)
    text: str = Field(min_length=1, max_length=16_000)


class Sampling(BaseModel):
    """Generation settings. ``history_turns`` counts whole turns, not raw messages.

    The penalties are sent to the endpoint, which may ignore them. Stored JSON
    from plan 01 still loads: its ``repeat_penalty`` is ignored.
    """

    model_config = ConfigDict(frozen=True, extra="ignore")

    temperature: float = Field(ge=0.0, le=2.0)
    top_p: float = Field(ge=0.0, le=1.0)
    max_tokens: int = Field(ge=16)  # the provider enforces the model's real limit
    history_turns: int = Field(ge=0, le=50)
    enable_thinking: bool = True
    frequency_penalty: float | None = Field(default=None, ge=-2.0, le=2.0)
    presence_penalty: float | None = Field(default=None, ge=-2.0, le=2.0)


class ChatPrompt(BaseModel):
    """A per-chat system prompt. ``append`` adds to the persona; ``replace`` replaces it."""

    model_config = ConfigDict(frozen=True)

    id: int | None = None
    mode: Literal["append", "replace"]
    text: str = Field(min_length=1, max_length=16_000)


class ActivePrompt(BaseModel):
    """Everything that shapes one reply. Each turn stores a snapshot of it."""

    model_config = ConfigDict(frozen=True)

    persona: Persona
    sampling: Sampling
    persona_version_id: int | None = None
    sampling_version_id: int | None = None
    chat_prompt: ChatPrompt | None = None
    nudge: str | None = None
    share_profile: bool = True

    def snapshot_json(self) -> str:
        return self.model_dump_json()
