"""One published event."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict

__all__ = ["Event", "RESYNC"]

RESYNC = "resync"


class Event(BaseModel):
    """An event with a process-wide increasing ``id``. ``topics`` route it to subscribers."""

    model_config = ConfigDict(frozen=True)

    id: int
    event: str
    data: dict[str, Any]
    topics: tuple[str, ...] = ()
    at: int
