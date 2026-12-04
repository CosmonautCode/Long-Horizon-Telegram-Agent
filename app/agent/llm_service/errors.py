"""Typed errors for the LLM domain. ``error_type`` on a failed turn is the class name."""

from __future__ import annotations

__all__ = [
    "LlmAuthError",
    "LlmCancelled",
    "LlmContextTooLong",
    "LlmError",
    "LlmGenerationError",
    "LlmModelNotFoundError",
    "LlmNotReady",
    "LlmRateLimitedError",
    "LlmTimeoutError",
    "LlmUnavailableError",
]


class LlmError(Exception):
    """Base error for the LLM domain."""


class LlmNotReady(LlmError):
    """No API key is configured, or ``configure`` was not called."""


class LlmGenerationError(LlmError):
    """The agent failed for a reason that is not a provider error (bad output, tool error)."""


class LlmAuthError(LlmError):
    """The provider refused the API key (401/403)."""


class LlmModelNotFoundError(LlmError):
    """The provider does not serve the configured model id."""


class LlmRateLimitedError(LlmError):
    """The provider returned 429 or a quota error after the client's retries."""


class LlmTimeoutError(LlmError):
    """The request took longer than the configured timeout."""


class LlmUnavailableError(LlmError):
    """The provider is unreachable or returned a 5xx error after retries."""


class LlmContextTooLong(LlmError):
    """The prompt and history exceed the model's context window."""


class LlmCancelled(LlmError):
    """An operator cancelled the generation."""
