"""Typed errors for the chat domain."""

from __future__ import annotations

__all__ = ["ChatNotLeft", "ChatServiceError", "ConfirmationMismatch", "TurnNotFound"]


class ChatServiceError(Exception):
    """Base error for the chat domain."""


class ConfirmationMismatch(ChatServiceError):
    """A destructive action needs the typed confirmation to match. The API maps it to 422."""


class ChatNotLeft(ChatServiceError):
    """Only a chat the bot has left can be removed. The API maps it to 409."""


class TurnNotFound(ChatServiceError):
    """No turn has this id. The API maps it to 404."""

    def __init__(self, turn_id: int):
        super().__init__(f"turn {turn_id} not found")
        self.turn_id = turn_id
