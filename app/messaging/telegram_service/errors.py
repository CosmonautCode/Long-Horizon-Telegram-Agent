"""Typed errors for the Telegram adapter."""

from __future__ import annotations

__all__ = ["TelegramNotRunning", "TelegramSendError", "TelegramServiceError"]


class TelegramServiceError(Exception):
    """Base error for the Telegram adapter."""


class TelegramNotRunning(TelegramServiceError):
    """No token is configured, or the bot is not started."""


class TelegramSendError(TelegramServiceError):
    """Telegram refused a send (blocked by user, chat not found, flood limit, ...)."""
