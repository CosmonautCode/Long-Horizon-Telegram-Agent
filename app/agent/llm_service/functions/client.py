"""The OpenAI-compatible client for the NVIDIA endpoint.

Module-level state: one pooled ``AsyncOpenAI`` client (timeout and retries
built in), the model id, and the last known provider state.
"""

from __future__ import annotations

from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AsyncOpenAI,
    AuthenticationError,
    PermissionDeniedError,
    RateLimitError,
)
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai_compatible import OpenAICompatibleProvider

from app.agent.llm_service.errors import LlmNotReady
from app.agent.llm_service.models.generation import ModelState
from app.foundation.common_service.clock import now_ms

__all__ = [
    "PROVIDER_NAME",
    "build_model",
    "check",
    "close",
    "configure",
    "model_id",
    "reset",
    "set_state",
    "state",
]

PROVIDER_NAME = "nvidia"

_client: AsyncOpenAI | None = None
_model_id = "unconfigured"
_state = ModelState(state="unconfigured", model="unconfigured")


def configure(
    *, api_key: str | None, base_url: str, model: str, timeout: float, max_retries: int
) -> None:
    global _client, _model_id, _state
    _model_id = model
    if not api_key:
        _client, _state = None, ModelState(state="unconfigured", model=model, detail="no API key")
        return
    _client = AsyncOpenAI(
        api_key=api_key, base_url=base_url, timeout=timeout, max_retries=max_retries
    )
    _state = ModelState(state="unknown", model=model)


def reset() -> None:
    """Forget the client without closing it (tests)."""
    global _client, _model_id, _state
    _client, _model_id = None, "unconfigured"
    _state = ModelState(state="unconfigured", model="unconfigured")


async def close() -> None:
    if _client is not None:
        await _client.close()


def model_id() -> str:
    return _model_id


def state() -> ModelState:
    return _state


def set_state(name: str, detail: str | None = None) -> ModelState:
    global _state
    _state = ModelState(state=name, model=_model_id, detail=detail, checked_at=now_ms())
    return _state


def build_model() -> OpenAIChatModel:
    if _client is None:
        raise LlmNotReady(f"LLM provider is {_state.state}: {_state.detail or 'not configured'}")
    provider = OpenAICompatibleProvider(PROVIDER_NAME, openai_client=_client)
    return OpenAIChatModel(_model_id, provider=provider)


async def check() -> ModelState:
    """List the provider's models and record whether ours is served. Never raises."""
    if _client is None:
        return _state
    try:
        page = await _client.models.list()
    except (AuthenticationError, PermissionDeniedError) as err:
        return set_state("auth_failed", err.message)
    except RateLimitError as err:
        return set_state("rate_limited", err.message)
    except (APIConnectionError, APITimeoutError) as err:
        return set_state("unreachable", str(err))
    except APIStatusError as err:
        return set_state("unreachable", f"HTTP {err.status_code}: {err.message}")
    served = {model.id for model in page.data}
    if _model_id not in served:
        return set_state("model_missing", f"{_model_id} is not in the provider's model list")
    return set_state("ready")
