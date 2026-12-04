"""Typed errors for the den (the Telegram Mini App)."""

from __future__ import annotations

__all__ = ["DenClosed", "DenError", "NotFromTelegram"]


class DenError(Exception):
    """Base error for the den."""


class NotFromTelegram(DenError):
    """The request has no valid Telegram sign-in data (opened outside Telegram, forged or too
    old). The den API maps it to 401."""


class DenClosed(DenError):
    """The viewer may not see the den (blocked, dangerous, or never met). Mapped to 403."""
