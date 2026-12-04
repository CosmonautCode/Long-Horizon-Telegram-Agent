"""Client-side limits for the hosted endpoint: concurrent calls and requests per minute.

Module-level state: a semaphore, a token bucket and a cool-down. Callers wait
for a slot; they are never rejected here. When the provider answers 429,
``backoff`` pauses every new request: 5 s, then 10, 20, 40, at most 60, until a
request succeeds again (``recovered``).
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

__all__ = ["backoff", "configure", "cooldown_left", "recovered", "reset", "slot", "usage"]

_capacity = 2
_rpm = 30
_semaphore: asyncio.Semaphore | None = None
_tokens = 30.0
_refilled_at = 0.0
_in_use = 0
_cooldown_until = 0.0
_strikes = 0
_first_pause, _MAX_PAUSE = 5.0, 60.0


def configure(*, max_concurrency: int, rpm: int, first_pause: float = 5.0) -> None:
    global _capacity, _rpm, _semaphore, _tokens, _refilled_at, _cooldown_until, _strikes
    global _first_pause
    _capacity, _rpm, _first_pause = max(1, max_concurrency), max(1, rpm), max(0.0, first_pause)
    _semaphore, _tokens, _refilled_at = None, float(_rpm), time.monotonic()
    _cooldown_until, _strikes = 0.0, 0


def backoff() -> float:
    """Pause all new requests after a 429. Each 429 in a row doubles the pause."""
    global _cooldown_until, _strikes
    _strikes += 1
    pause = min(_MAX_PAUSE, _first_pause * 2 ** (_strikes - 1))
    _cooldown_until = max(_cooldown_until, time.monotonic() + pause)
    return pause


def recovered() -> None:
    global _strikes
    _strikes = 0


def cooldown_left() -> float:
    return max(0.0, _cooldown_until - time.monotonic())


async def _wait_cooldown() -> None:
    while (left := cooldown_left()) > 0:
        await asyncio.sleep(left)


def reset() -> None:
    configure(max_concurrency=2, rpm=30)


def _sem() -> asyncio.Semaphore:
    global _semaphore
    if _semaphore is None:
        _semaphore = asyncio.Semaphore(_capacity)
    return _semaphore


async def _take_token() -> None:
    global _tokens, _refilled_at
    while True:
        now = time.monotonic()
        _tokens = min(float(_rpm), _tokens + (now - _refilled_at) * _rpm / 60.0)
        _refilled_at = now
        if _tokens >= 1.0:
            _tokens -= 1.0
            return
        await asyncio.sleep((1.0 - _tokens) * 60.0 / _rpm)


@asynccontextmanager
async def slot() -> AsyncIterator[None]:
    """Wait for a request token, then hold one of the concurrent slots."""
    global _in_use
    await _wait_cooldown()
    await _take_token()
    async with _sem():
        _in_use += 1
        try:
            yield
        finally:
            _in_use -= 1


def usage() -> dict[str, float]:
    return {
        "in_use": _in_use,
        "capacity": _capacity,
        "rpm": _rpm,
        "tokens": round(_tokens, 2),
        "cooldown_s": round(cooldown_left(), 1),
    }
