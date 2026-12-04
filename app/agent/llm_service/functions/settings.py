"""Sampling values → pydantic-ai ``ModelSettings`` for the NVIDIA endpoint."""

from __future__ import annotations

from pydantic_ai.settings import ModelSettings

from app.agent.prompt_service.models.prompt import Sampling

__all__ = ["to_model_settings"]


def to_model_settings(sampling: Sampling) -> ModelSettings:
    """Thinking is switched through ``chat_template_kwargs``, as in NVIDIA's example."""
    settings: ModelSettings = {
        "temperature": sampling.temperature,
        "top_p": sampling.top_p,
        "max_tokens": sampling.max_tokens,
        "extra_body": {"chat_template_kwargs": {"enable_thinking": sampling.enable_thinking}},
    }
    if sampling.frequency_penalty is not None:
        settings["frequency_penalty"] = sampling.frequency_penalty
    if sampling.presence_penalty is not None:
        settings["presence_penalty"] = sampling.presence_penalty
    return settings
