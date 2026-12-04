"""EventsManager facade: publish events and serve them as an SSE stream."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from app.foundation.events_service.functions import hub as events_hub
from app.foundation.events_service.functions import sse as events_sse
from app.foundation.events_service.models.event import RESYNC, Event

__all__ = ["EventsManager"]


class EventsManager:
    """Orchestrates event publication and SSE streams; stateless."""

    def __init__(self, *, heartbeat_seconds: float = 15.0):
        self._heartbeat_seconds = heartbeat_seconds

    def publish(self, event: str, data: dict[str, Any], topics: tuple[str, ...] = ()) -> Event:
        return events_hub.publish(event, data, topics)

    async def stream(
        self, *, topics: frozenset[str] = frozenset(), last_event_id: int | None = None
    ) -> AsyncIterator[str]:
        """Yield SSE frames: retry hint, replayed events, then live events and heartbeats."""
        subscription = events_hub.subscribe(topics)
        try:
            yield events_sse.retry_line()
            sent_up_to = last_event_id or 0
            if last_event_id is not None:
                for event in events_hub.replay(last_event_id, topics):
                    sent_up_to = event.id
                    yield events_sse.format_event(event)
            while True:
                event = await events_hub.next_event(subscription, self._heartbeat_seconds)
                if event is None:
                    yield events_sse.HEARTBEAT
                elif event.id > sent_up_to or event.event == RESYNC:
                    yield events_sse.format_event(event)
        finally:
            events_hub.unsubscribe(subscription)
