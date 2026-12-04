"""In-process event hub.

Module-level state: an increasing event id, one bounded queue per connection
(server-generated id), and a ring buffer for ``Last-Event-ID`` replay. All
access happens on the event loop thread, so no lock is needed.
"""

from __future__ import annotations

import asyncio
import uuid
from collections import deque
from dataclasses import dataclass, field
from typing import Any

from app.foundation.common_service.clock import now_ms
from app.foundation.events_service.models.event import RESYNC, Event

__all__ = [
    "QUEUE_SIZE",
    "RING_SIZE",
    "Subscription",
    "next_event",
    "publish",
    "replay",
    "reset",
    "subscribe",
    "subscriber_count",
    "unsubscribe",
]

QUEUE_SIZE = 500
RING_SIZE = 1000


@dataclass(eq=False)
class Subscription:
    """One live connection. An empty ``topics`` set receives every event."""

    id: str
    topics: frozenset[str]
    queue: asyncio.Queue[Event] = field(default_factory=lambda: asyncio.Queue(QUEUE_SIZE))
    overflowed: bool = False


_last_id = 0
_subscribers: dict[str, Subscription] = {}
_ring: deque[Event] = deque(maxlen=RING_SIZE)


def reset() -> None:
    """Drop all state (tests and shutdown)."""
    global _last_id
    _last_id = 0
    _subscribers.clear()
    _ring.clear()


def _wants(subscription: Subscription, event: Event) -> bool:
    if not subscription.topics or not event.topics:
        return True
    return bool(subscription.topics.intersection(event.topics))


def _deliver(subscription: Subscription, event: Event) -> None:
    if subscription.overflowed:
        return
    try:
        subscription.queue.put_nowait(event)
    except asyncio.QueueFull:
        subscription.overflowed = True
        subscription.queue.get_nowait()
        resync = Event(id=event.id, event=RESYNC, data={}, at=event.at)
        subscription.queue.put_nowait(resync)


def publish(event: str, data: dict[str, Any], topics: tuple[str, ...] = ()) -> Event:
    """Store the event in the ring and queue it for every interested subscriber."""
    global _last_id
    _last_id += 1
    record = Event(id=_last_id, event=event, data=data, topics=topics, at=now_ms())
    _ring.append(record)
    for subscription in list(_subscribers.values()):
        if _wants(subscription, record):
            _deliver(subscription, record)
    return record


def subscribe(topics: frozenset[str] = frozenset()) -> Subscription:
    subscription = Subscription(id=uuid.uuid4().hex, topics=topics)
    _subscribers[subscription.id] = subscription
    return subscription


def unsubscribe(subscription: Subscription) -> None:
    _subscribers.pop(subscription.id, None)


def replay(after_id: int, topics: frozenset[str] = frozenset()) -> list[Event]:
    """Events newer than ``after_id`` still in the ring, filtered by topic.

    When events after ``after_id`` already left the ring, the result starts with
    a ``resync`` event so the client reloads instead of missing data.
    """
    probe = Subscription(id="replay", topics=topics)
    events = [event for event in _ring if event.id > after_id and _wants(probe, event)]
    if _ring and after_id < _ring[0].id - 1:
        gap = Event(id=_ring[0].id - 1, event=RESYNC, data={}, at=_ring[0].at)
        events.insert(0, gap)
    return events


async def next_event(subscription: Subscription, timeout: float) -> Event | None:
    """Wait for the next event. ``None`` on timeout (time to send a heartbeat)."""
    try:
        event = await asyncio.wait_for(subscription.queue.get(), timeout)
    except TimeoutError:
        return None
    if event.event == RESYNC:
        subscription.overflowed = False
    return event


def subscriber_count() -> int:
    return len(_subscribers)
