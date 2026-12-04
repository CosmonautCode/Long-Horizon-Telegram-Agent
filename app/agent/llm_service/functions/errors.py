"""Map pydantic-ai provider errors to LLM domain errors and provider states."""

from __future__ import annotations

from pydantic_ai.exceptions import (
    ModelAPIError,
    ModelAuthenticationError,
    ModelConnectionError,
    ModelContextWindowExceededError,
    ModelNotFoundError,
    ModelQuotaExceededError,
    ModelRateLimitError,
    ModelTimeoutError,
    ModelUnavailableError,
)

from app.agent.llm_service.errors import (
    LlmAuthError,
    LlmContextTooLong,
    LlmError,
    LlmModelNotFoundError,
    LlmRateLimitedError,
    LlmTimeoutError,
    LlmUnavailableError,
)

__all__ = ["map_provider_error"]

# Most specific first. The state is recorded for the health check; None keeps the state.
_TABLE: list[tuple[type[ModelAPIError], type[LlmError], str | None]] = [
    (ModelAuthenticationError, LlmAuthError, "auth_failed"),
    (ModelNotFoundError, LlmModelNotFoundError, "model_missing"),
    (ModelContextWindowExceededError, LlmContextTooLong, None),
    (ModelRateLimitError, LlmRateLimitedError, "rate_limited"),
    (ModelQuotaExceededError, LlmRateLimitedError, "rate_limited"),
    (ModelTimeoutError, LlmTimeoutError, None),
    (ModelConnectionError, LlmUnavailableError, "unreachable"),
    (ModelUnavailableError, LlmUnavailableError, "unreachable"),
]


def map_provider_error(err: ModelAPIError) -> tuple[LlmError, str | None]:
    """The domain error to raise and the provider state to record (or ``None``)."""
    for source, target, state in _TABLE:
        if isinstance(err, source):
            return target(str(err)), state
    return LlmUnavailableError(str(err)), None
