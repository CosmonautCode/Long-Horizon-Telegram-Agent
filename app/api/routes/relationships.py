"""Relationship routes: the list, one person's detail, operator controls, guidance, stats."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import relationship_manager
from app.api.schemas.relationships import GuidanceIn, LockIn, TrackingIn, TrustIn
from app.api.schemas.social import PrivateDmsIn
from app.foundation.database_service.models import RelationshipRecord
from app.mind.relationship_service.service import RelationshipManager

__all__ = ["router"]

router = APIRouter(prefix="/api/v1", tags=["relationships"])
Manager = RelationshipManager


@router.get("/relationships")
async def relationships(manager: Manager = Depends(relationship_manager)) -> list[dict[str, Any]]:
    return await manager.list()


@router.get("/relationships/stats")
async def stats(
    days: int = Query(default=30, ge=1, le=365), manager: Manager = Depends(relationship_manager)
) -> dict[str, Any]:
    return await manager.stats(days)


@router.get("/relationships/guidance")
async def guidance(manager: Manager = Depends(relationship_manager)) -> dict[str, str]:
    return await manager.guidance()


@router.put("/relationships/guidance")
async def save_guidance(
    body: GuidanceIn, manager: Manager = Depends(relationship_manager)
) -> dict[str, str]:
    return await manager.save_guidance(body.guidance)


@router.get("/relationships/{user_id}")
async def detail(user_id: int, manager: Manager = Depends(relationship_manager)) -> dict[str, Any]:
    return await manager.detail(user_id)


@router.put("/relationships/{user_id}/trust", response_model=RelationshipRecord)
async def set_trust(
    user_id: int, body: TrustIn, manager: Manager = Depends(relationship_manager)
) -> RelationshipRecord:
    return await manager.set_trust(user_id, body.trust, body.reason, body.feeling)


@router.put("/relationships/{user_id}/lock", response_model=RelationshipRecord)
async def lock(
    user_id: int, body: LockIn, manager: Manager = Depends(relationship_manager)
) -> RelationshipRecord:
    return await manager.set_locked(user_id, body.locked)


@router.put("/relationships/{user_id}/tracking", response_model=RelationshipRecord)
async def tracking(
    user_id: int, body: TrackingIn, manager: Manager = Depends(relationship_manager)
) -> RelationshipRecord:
    return await manager.set_enabled(user_id, body.enabled)


@router.post("/relationships/{user_id}/reset", response_model=RelationshipRecord)
async def reset(
    user_id: int, manager: Manager = Depends(relationship_manager)
) -> RelationshipRecord:
    return await manager.reset(user_id)


@router.put("/relationships/{user_id}/private-dms", response_model=RelationshipRecord)
async def private_dms(
    user_id: int, body: PrivateDmsIn, manager: Manager = Depends(relationship_manager)
) -> RelationshipRecord:
    return await manager.set_private_dms(user_id, body.enabled)


@router.post("/relationships/{user_id}/unblock", response_model=RelationshipRecord)
async def unblock(
    user_id: int, manager: Manager = Depends(relationship_manager)
) -> RelationshipRecord:
    return await manager.unblock(user_id)
