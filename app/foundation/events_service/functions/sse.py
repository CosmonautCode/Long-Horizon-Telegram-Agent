"""Server-Sent Events wire format."""

from __future__ import annotations

import json

from app.foundation.events_service.models.event import Event

__all__ = ["HEARTBEAT", "RETRY_MS", "format_event", "retry_line"]

RETRY_MS = 3000
HEARTBEAT = ": ping\n\n"


def format_event(event: Event) -> str:
    """One SSE frame with ``id``, named ``event`` and one-line JSON ``data``."""
    payload = json.dumps(event.data, separators=(",", ":"), default=str)
    return f"id: {event.id}\nevent: {event.event}\ndata: {payload}\n\n"


def retry_line() -> str:
    return f"retry: {RETRY_MS}\n\n"
