"""Logging filter that masks secrets: NVIDIA API keys and Telegram bot tokens.

A leaf module: it imports nothing from ``app``, so ``main`` can install it first.
"""

from __future__ import annotations

import logging
import re

__all__ = ["RedactingFilter", "install", "redact"]

_PATTERNS = (
    re.compile(r"nvapi-[A-Za-z0-9_\-]{6,}"),
    # No word boundary before the digits: in Bot API URLs the token follows "bot" directly.
    re.compile(r"(?<!\d)\d{6,12}:[A-Za-z0-9_\-]{30,}"),
)


def redact(text: str) -> str:
    for pattern in _PATTERNS:
        text = pattern.sub(lambda m: m.group(0)[:6] + "••••" + m.group(0)[-4:], text)
    return text


class RedactingFilter(logging.Filter):
    """Masks secrets in the final message, including formatted arguments."""

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        masked = redact(message)
        if masked != message:
            record.msg, record.args = masked, None
        return True


def install(logger: logging.Logger | None = None) -> None:
    """Add the filter to every handler of ``logger`` (the root logger by default)."""
    target = logger or logging.getLogger()
    for handler in target.handlers:
        if not any(isinstance(f, RedactingFilter) for f in handler.filters):
            handler.addFilter(RedactingFilter())
