"""Composition root for the hosted language model."""

from __future__ import annotations

from app.agent.llm_service.functions import client as _client
from app.agent.llm_service.functions import limiter as _limiter
from app.agent.llm_service.functions import toolset as _toolset
from app.agent.llm_service.service import LlmManager
from app.config import Settings

__all__ = ["configure", "configure_tools", "get_llm_manager"]


def configure(settings: Settings) -> None:
    key = settings.NVIDIA_API_KEY
    _client.configure(
        api_key=key.get_secret_value() if key else None,
        base_url=settings.LLM_BASE_URL,
        model=settings.LLM_MODEL,
        timeout=settings.LLM_TIMEOUT_SECONDS,
        max_retries=settings.LLM_MAX_RETRIES,
    )
    _limiter.configure(
        max_concurrency=settings.LLM_MAX_CONCURRENCY,
        rpm=settings.LLM_RATE_LIMIT_RPM,
        first_pause=settings.LLM_BACKOFF_SECONDS,
    )


def configure_tools(provider: _toolset.Provider | None) -> None:
    """Register where runs get their tools (the tool service's ``active_tools``)."""
    _toolset.configure(provider)


def get_llm_manager() -> LlmManager:
    return LlmManager()
