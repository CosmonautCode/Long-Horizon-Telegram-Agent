"""Server-Sent Events stream."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import StreamingResponse

from app.api.dependencies import events_manager
from app.foundation.events_service.service import EventsManager

__all__ = ["router"]

router = APIRouter(prefix="/api/v1", tags=["events"])


@router.get("/events")
async def events(
    topics: str = Query(default="", description="Comma-separated topics, e.g. chat:-100,system"),
    last_event_id: int | None = Header(default=None),
    manager: EventsManager = Depends(events_manager),
) -> StreamingResponse:
    wanted = frozenset(t.strip() for t in topics.split(",") if t.strip())
    return StreamingResponse(
        manager.stream(topics=wanted, last_event_id=last_event_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
