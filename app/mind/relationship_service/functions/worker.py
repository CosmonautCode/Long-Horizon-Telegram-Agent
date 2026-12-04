"""Background work for relationships, so replies never wait for it.

Module-level state: one queue, one consumer task, one periodic decay task, the
users with a review already queued, and the times of recent reviews (for the
hourly cap). ``drain`` runs queued jobs in the caller, for tests.
"""

from __future__ import annotations

import asyncio
import logging
from collections import deque
from collections.abc import Awaitable, Callable
from contextlib import suppress
from dataclasses import dataclass

from app.foundation.common_service.clock import now_ms

__all__ = ["Job", "allow_review", "drain", "reset", "start", "stop", "submit"]

logger = logging.getLogger(__name__)

_HOUR = 3_600_000
_DECAY_SECONDS = 6 * 3600


@dataclass(frozen=True)
class Job:
    """``kind`` is ``observe`` (message_id, user_id, text) or ``review`` (user_id)."""

    kind: str
    user_id: int
    message_id: int | None = None
    text: str | None = None


Handler = Callable[[Job], Awaitable[None]]
_queue: asyncio.Queue[Job] = asyncio.Queue()
_queued_reviews: set[int] = set()
_review_times: deque[int] = deque()
_tasks: list[asyncio.Task] = []


def reset() -> None:
    global _queue
    _queue = asyncio.Queue()
    _queued_reviews.clear()
    _review_times.clear()


def submit(job: Job) -> None:
    """Queue a job. A review already waiting for the same person is not queued twice."""
    if job.kind == "review":
        if job.user_id in _queued_reviews:
            return
        _queued_reviews.add(job.user_id)
    _queue.put_nowait(job)


def allow_review(per_hour: int, now: int | None = None) -> bool:
    """Count a review against the hourly cap. ``False`` when the cap is reached."""
    now = now or now_ms()
    while _review_times and _review_times[0] <= now - _HOUR:
        _review_times.popleft()
    if len(_review_times) >= per_hour:
        return False
    _review_times.append(now)
    return True


async def _run(job: Job, handler: Handler) -> None:
    """The handler catches the errors it expects; see ``jobs.handle``."""
    if job.kind == "review":
        _queued_reviews.discard(job.user_id)
    await handler(job)


async def drain(handler: Handler) -> int:
    """Run every queued job now, including jobs the handler queues. Returns the count."""
    count = 0
    while not _queue.empty():
        await _run(_queue.get_nowait(), handler)
        count += 1
    return count


async def _consume(handler: Handler) -> None:
    while True:
        job = await _queue.get()
        await _run(job, handler)


async def _periodic(task: Callable[[], Awaitable[object]]) -> None:
    while True:
        await task()
        await asyncio.sleep(_DECAY_SECONDS)


def _log_end(task: asyncio.Task) -> None:
    if not task.cancelled() and task.exception() is not None:
        logger.error("Relationship worker stopped", exc_info=task.exception())


def start(handler: Handler, periodic: Callable[[], Awaitable[object]]) -> None:
    if _tasks:
        return
    for coro in (_consume(handler), _periodic(periodic)):
        task = asyncio.create_task(coro)
        task.add_done_callback(_log_end)
        _tasks.append(task)


async def stop() -> None:
    tasks = list(_tasks)
    _tasks.clear()
    for task in tasks:
        task.cancel()
    for task in tasks:
        with suppress(asyncio.CancelledError):
            await task
