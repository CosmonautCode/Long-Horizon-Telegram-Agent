"""Typed errors for the conversation domain."""

from __future__ import annotations

__all__ = [
    "ChatNotFound",
    "ConfirmationMismatch",
    "ConversationError",
    "MessageNotEditable",
    "OutboxItemNotFound",
    "OutboxItemNotPending",
]


class ConversationError(Exception):
    """Base error for the conversation domain."""


class ChatNotFound(ConversationError):
    """No chat has this id. The API maps it to 404."""

    def __init__(self, chat_id: int):
        super().__init__(f"chat {chat_id} not found")
        self.chat_id = chat_id


class MessageNotEditable(ConversationError):
    """Only bot messages that reached Telegram can be edited or deleted. The API maps it to 409."""

    def __init__(self, message_id: int):
        super().__init__(f"message {message_id} is not a delivered bot message")
        self.message_id = message_id


class ConfirmationMismatch(ConversationError):
    """A destructive action needs the typed confirmation to match. The API maps it to 422."""


class OutboxItemNotFound(ConversationError):
    """No Outbox item has this id. The API maps it to 404."""


class OutboxItemNotPending(ConversationError):
    """The Outbox item was already sent, rejected or expired. The API maps it to 409."""
