"""Typed errors for the insight domain."""

from __future__ import annotations

__all__ = ["InsightBusy", "InsightError", "UnsafeQuery"]


class InsightError(Exception):
    """Base error for the insight domain. The API maps it to 422."""


class UnsafeQuery(InsightError):
    """The generated SQL is not a single read-only SELECT."""


class InsightBusy(InsightError):
    """Replies use all model capacity now; insights wait. The API maps it to 503."""
