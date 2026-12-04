"""Analytics views and AI insights."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import analytics_manager, insight_manager
from app.api.schemas.console import AskIn
from app.insight.analytics_service.service import AnalyticsManager, AnalyticsQuery
from app.insight.insight_service.service import InsightManager

__all__ = ["router"]

router = APIRouter(prefix="/api/v1", tags=["insights"])

View = Literal[
    "traffic",
    "heatmap",
    "performance",
    "tokens",
    "reliability",
    "engagement",
    "feedback",
    "compare",
]


@router.get("/analytics/overview")
async def overview(
    tz: int = Query(default=0, ge=-840, le=840),
    manager: AnalyticsManager = Depends(analytics_manager),
) -> dict[str, Any]:
    return await manager.overview(tz_offset_min=tz)


@router.get("/analytics/den")
async def den(
    tz: int = Query(default=0, ge=-840, le=840),
    manager: AnalyticsManager = Depends(analytics_manager),
) -> dict[str, Any]:
    return await manager.den(tz_offset_min=tz)


@router.get("/analytics/graph")
async def graph(
    since: int, until: int, manager: AnalyticsManager = Depends(analytics_manager)
) -> dict[str, Any]:
    return await manager.graph(since=since, until=until)


@router.get("/analytics/{view}")
async def analytics_view(
    view: View,
    since: int,
    until: int,
    bucket: Literal["hour", "day"] = "day",
    tz: int = Query(default=0, ge=-840, le=840),
    chat_id: int | None = None,
    chat_type: str | None = None,
    dimension: Literal["persona", "sampling", "chat_prompt", "thinking"] = "sampling",
    manager: AnalyticsManager = Depends(analytics_manager),
) -> dict[str, Any]:
    query = AnalyticsQuery(
        since=since,
        until=until,
        bucket=bucket,
        tz_offset_min=tz,
        chat_id=chat_id,
        chat_type=chat_type,
    )
    return await manager.view(view, query, dimension=dimension)


@router.post("/chats/{chat_id}/summary")
async def summarize(
    chat_id: int, manager: InsightManager = Depends(insight_manager)
) -> dict[str, Any]:
    return await manager.summarize_chat(chat_id)


@router.get("/chats/{chat_id}/summaries")
async def summaries(
    chat_id: int, manager: InsightManager = Depends(insight_manager)
) -> list[dict[str, Any]]:
    return await manager.summaries(chat_id)


@router.post("/insights/ask")
async def ask(body: AskIn, manager: InsightManager = Depends(insight_manager)) -> dict[str, Any]:
    return await manager.ask_data(body.question)
