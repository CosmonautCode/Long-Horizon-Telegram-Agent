"""Stored prompt versions as the console shows them."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from app.agent.prompt_service.models.prompt import Sampling

__all__ = ["ChatPromptVersion", "PersonaVersion", "SamplingVersion"]


class PersonaVersion(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    name: str
    text: str
    label: str | None = None
    created_at: int
    active: bool = False
    turns: int = 0


class SamplingVersion(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    label: str | None = None
    sampling: Sampling
    created_at: int
    active: bool = False
    turns: int = 0


class ChatPromptVersion(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    chat_id: int
    mode: str
    text: str
    created_at: int
    active: bool = False
    turns: int = 0
