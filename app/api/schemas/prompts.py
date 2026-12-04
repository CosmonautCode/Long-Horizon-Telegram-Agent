"""Schemas for persona, sampling and per-chat prompt endpoints."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.agent.prompt_service.models import Persona, Sampling

__all__ = ["ChatPromptIn", "ChatSamplingIn", "NudgeIn", "PersonaIn", "SamplingIn"]


class PersonaIn(BaseModel):
    persona: Persona
    label: str | None = Field(default=None, max_length=80)
    activate: bool = False


class SamplingIn(BaseModel):
    sampling: Sampling
    label: str | None = Field(default=None, max_length=80)
    activate: bool = False


class ChatPromptIn(BaseModel):
    mode: Literal["append", "replace"]
    text: str = Field(min_length=1, max_length=16_000)


class NudgeIn(BaseModel):
    text: str = Field(max_length=2000)


class ChatSamplingIn(BaseModel):
    sampling_version_id: int | None = None
