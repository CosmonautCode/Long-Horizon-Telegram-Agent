"""In-memory log ring buffer for the console's live log view.

Module-level state: the handler and its buffer. ``install`` attaches it to the
root logger once. Lines pass through the secret-redacting filter first.
"""

from __future__ import annotations

import logging
from collections import deque
from typing import Any

from app.foundation.system_service.log_redaction import RedactingFilter

__all__ = ["CAPACITY", "install", "lines", "reset"]

CAPACITY = 2000
_LEVELS = {"DEBUG": 10, "INFO": 20, "WARNING": 30, "ERROR": 40, "CRITICAL": 50}


class _RingHandler(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.buffer: deque[dict[str, Any]] = deque(maxlen=CAPACITY)
        self.seq = 0
        self.addFilter(RedactingFilter())

    def emit(self, record: logging.LogRecord) -> None:
        self.seq += 1
        self.buffer.append(
            {
                "seq": self.seq,
                "at": int(record.created * 1000),
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
            }
        )


_handler: _RingHandler | None = None


def install() -> None:
    global _handler
    if _handler is None:
        _handler = _RingHandler()
        logging.getLogger().addHandler(_handler)


def reset() -> None:
    global _handler
    if _handler is not None:
        logging.getLogger().removeHandler(_handler)
    _handler = None


def lines(*, level: str = "INFO", q: str | None = None, after: int = 0, limit: int = 500):
    if _handler is None:
        return []
    floor = _LEVELS.get(level.upper(), 20)
    needle = (q or "").lower()
    found = [
        line
        for line in _handler.buffer
        if line["seq"] > after
        and _LEVELS.get(line["level"], 0) >= floor
        and (not needle or needle in line["message"].lower() or needle in line["logger"].lower())
    ]
    return found[-limit:]
