"""Typed errors for the relationship domain."""

from __future__ import annotations

__all__ = ["RelationshipError", "RelationshipNotFound", "ReviewFailed", "SentimentUnavailable"]


class RelationshipError(Exception):
    """Base error for the relationship domain."""


class RelationshipNotFound(RelationshipError):
    """No relationship with this person yet."""


class SentimentUnavailable(RelationshipError):
    """The local sentiment model could not be loaded."""


class ReviewFailed(RelationshipError):
    """A relationship review got no usable answer from the model."""
