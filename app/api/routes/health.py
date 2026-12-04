"""Liveness, readiness and component health."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.agent.llm_service.service import LlmManager
from app.api.dependencies import database_manager, llm_manager, telegram_manager
from app.api.schemas.system import ComponentHealth, LiveResponse, ReadyResponse
from app.foundation.database_service.service import DatabaseManager
from app.messaging.telegram_service.service import TelegramManager

__all__ = ["router"]

router = APIRouter(tags=["health"])


@router.get("/health/live", response_model=LiveResponse)
async def live() -> LiveResponse:
    return LiveResponse()


@router.get("/health/ready", response_model=ReadyResponse)
async def ready(
    database: DatabaseManager = Depends(database_manager),
    llm: LlmManager = Depends(llm_manager),
    telegram: TelegramManager = Depends(telegram_manager),
) -> ReadyResponse:
    """``ready`` needs only the database. Model and Telegram states are reported, not required."""
    db = await database.health()
    model, bot = llm.state(), telegram.state()
    components = [
        ComponentHealth(name=db.name, ok=db.ok, detail=db.detail),
        ComponentHealth(
            name="model", ok=model.state == "ready", state=model.state, detail=model.detail
        ),
        ComponentHealth(
            name="telegram", ok=bot.state == "polling", state=bot.state, detail=bot.detail
        ),
    ]
    return ReadyResponse(ready=db.ok, components=components)
