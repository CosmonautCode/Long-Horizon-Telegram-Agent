"""Running generations by key (the turn id), so an operator can cancel one.

Module-level state: key → task, and the keys that were cancelled on purpose.
Cancelling the task closes the HTTP stream, so the provider stops work too.
"""

from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from typing import Any, TypeVar

from app.agent.llm_service.errors import LlmCancelled

__all__ = ["cancel", "keys", "reset", "run"]

T = TypeVar("T")

_tasks: dict[str, asyncio.Task[Any]] = {}
_cancelled: set[str] = set()


def reset() -> None:
    _tasks.clear()
    _cancelled.clear()


async def run(key: str | None, work: Coroutine[Any, Any, T]) -> T:
    """Run ``work`` as a task. Raises ``LlmCancelled`` when ``cancel(key)`` stopped it."""
    if key is None:
        return await work
    task = asyncio.ensure_future(work)
    _tasks[key] = task
    try:
        return await task
    except asyncio.CancelledError:
        if key in _cancelled:
            raise LlmCancelled(f"generation {key} was cancelled") from None
        raise
    finally:
        _tasks.pop(key, None)
        _cancelled.discard(key)


def cancel(key: str) -> bool:
    """Cancel a running generation. ``False`` when nothing runs under ``key``."""
    task = _tasks.get(key)
    if task is None or task.done():
        return False
    _cancelled.add(key)
    task.cancel()
    return True


def keys() -> list[str]:
    return list(_tasks)
