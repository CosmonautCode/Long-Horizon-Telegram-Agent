"""Run the den site next to the console, in the same process, on 127.0.0.1:<DEN_PORT>.

Module-level state: the running uvicorn server and its task, so ``stop`` can end them.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import Iterator
from contextlib import suppress

import uvicorn

from app.api.den.app import create_den_app

__all__ = ["start", "stop"]

logger = logging.getLogger(__name__)


class _DenServer(uvicorn.Server):
    """Leaves signal handling to the console's server, which owns Ctrl+C and shutdown."""

    @contextlib.contextmanager
    def capture_signals(self) -> Iterator[None]:
        yield


_server: uvicorn.Server | None = None
_task: asyncio.Task | None = None


def start(port: int, bot_token: str | None) -> None:
    """Serve the den on localhost only; a Cloudflare Tunnel publishes it."""
    global _server, _task
    if _task is not None:
        return
    config = uvicorn.Config(
        create_den_app(bot_token), host="127.0.0.1", port=port, log_level="warning",
        lifespan="off", proxy_headers=True,
    )  # fmt: skip
    _server = _DenServer(config)
    _task = asyncio.create_task(_server.serve())
    logger.info("The den (Mini App) is on http://127.0.0.1:%s", port)


async def stop() -> None:
    global _server, _task
    server, task, _server, _task = _server, _task, None, None
    if server is None or task is None:
        return
    server.should_exit = True
    with suppress(asyncio.CancelledError):
        await asyncio.wait_for(task, timeout=5)
