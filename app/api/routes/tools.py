"""Tool routes: the tools the model gets, their settings, and how they are used."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from app.agent.tool_service.service import ToolManager
from app.api.dependencies import tool_manager
from app.foundation.common_service.models.tools import (
    ToolsConfig,
    ToolsOverview,
    ToolsSwitch,
    ToolUpdate,
    ToolView,
)

__all__ = ["router"]

router = APIRouter(prefix="/api/v1", tags=["tools"])


@router.get("/tools", response_model=ToolsOverview)
async def tools(
    days: int = Query(default=7, ge=1, le=365),
    tz: int = Query(default=0, ge=-840, le=840),
    manager: ToolManager = Depends(tool_manager),
) -> ToolsOverview:
    return await manager.overview(days=days, tz_offset_min=tz)


@router.get("/tools/calls")
async def tool_calls(
    tool: str | None = None,
    limit: int = Query(default=50, ge=1, le=500),
    manager: ToolManager = Depends(tool_manager),
) -> list[dict[str, Any]]:
    return await manager.recent_calls(tool_name=tool, limit=limit)


@router.put("/tools/switch", response_model=ToolsConfig)
async def switch(body: ToolsSwitch, manager: ToolManager = Depends(tool_manager)) -> ToolsConfig:
    return await manager.set_enabled(body.enabled)


@router.patch("/tools/{name}", response_model=ToolView)
async def update_tool(
    name: str, body: ToolUpdate, manager: ToolManager = Depends(tool_manager)
) -> ToolView:
    return await manager.update(name, body)
