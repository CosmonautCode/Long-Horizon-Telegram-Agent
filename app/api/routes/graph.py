"""Knowledge graph links (operator edits) and the Outbox (plan 07)."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Body, Depends, Query

from app.api.dependencies import conversation_manager, social_manager
from app.api.schemas.graph import LinkIn, LinkPatch
from app.foundation.common_service.models.outreach import OutboxEditIn
from app.foundation.database_service.errors import RecordNotFound
from app.messaging.conversation_service.service import ConversationManager
from app.mind.social_service.service import SocialManager

__all__ = ["router"]

router = APIRouter(prefix="/api/v1", tags=["graph"])
Status = Literal["pending", "sent", "rejected", "failed", "expired"]


@router.get("/graph/links")
async def links(manager: SocialManager = Depends(social_manager)) -> list[dict[str, Any]]:
    return await manager.links()


@router.post("/graph/links")
async def add_link(body: LinkIn, manager: SocialManager = Depends(social_manager)) -> dict:
    return await manager.add_link(body.user_a, body.user_b, body.kind, body.reason)


@router.patch("/graph/links/{link_id}")
async def update_link(
    link_id: int, body: LinkPatch, manager: SocialManager = Depends(social_manager)
) -> dict[str, bool]:
    if not await manager.update_link(link_id, body.kind, body.reason):
        raise RecordNotFound(f"no link {link_id}")
    return {"updated": True}


@router.delete("/graph/links/{link_id}")
async def delete_link(
    link_id: int, manager: SocialManager = Depends(social_manager)
) -> dict[str, bool]:
    if not await manager.delete_link(link_id):
        raise RecordNotFound(f"no link {link_id}")
    return {"deleted": True}


@router.get("/outbox")
async def outbox(
    status: Status | None = None,
    chat_id: int | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    manager: ConversationManager = Depends(conversation_manager),
) -> list[dict[str, Any]]:
    return await manager.outbox(status=status, target_chat_id=chat_id, limit=limit)


@router.post("/outbox/{item_id}/approve")
async def approve(
    item_id: int,
    body: OutboxEditIn = Body(default_factory=OutboxEditIn),
    manager: ConversationManager = Depends(conversation_manager),
) -> dict[str, Any]:
    return await manager.approve_outbox(item_id, body.text)


@router.post("/outbox/{item_id}/reject")
async def reject(
    item_id: int, manager: ConversationManager = Depends(conversation_manager)
) -> dict[str, Any]:
    return await manager.reject_outbox(item_id)
