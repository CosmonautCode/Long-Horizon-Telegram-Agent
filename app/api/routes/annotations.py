"""Tags and canned replies, search, and the turn inspector."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import chat_manager
from app.api.schemas.control import CannedIn, TagIn
from app.messaging.chat_service.service import ChatManager

__all__ = ["router"]

router = APIRouter(prefix="/api/v1", tags=["annotations"])


@router.get("/tags")
async def tags(manager: ChatManager = Depends(chat_manager)) -> list[dict[str, Any]]:
    return await manager.tags()


@router.post("/tags")
async def add_tag(body: TagIn, manager: ChatManager = Depends(chat_manager)) -> dict[str, int]:
    return {"id": await manager.add_tag(body.name, body.color)}


@router.delete("/tags/{tag_id}")
async def delete_tag(tag_id: int, manager: ChatManager = Depends(chat_manager)) -> dict[str, bool]:
    await manager.delete_tag(tag_id)
    return {"deleted": True}


@router.get("/canned")
async def canned(manager: ChatManager = Depends(chat_manager)) -> list[dict[str, Any]]:
    return await manager.canned()


@router.post("/canned")
async def add_canned(
    body: CannedIn, manager: ChatManager = Depends(chat_manager)
) -> dict[str, int]:
    return {"id": await manager.add_canned(body.title, body.text)}


@router.delete("/canned/{canned_id}")
async def delete_canned(
    canned_id: int, manager: ChatManager = Depends(chat_manager)
) -> dict[str, bool]:
    await manager.delete_canned(canned_id)
    return {"deleted": True}


@router.get("/search")
async def search(
    q: str = Query(min_length=1, max_length=200),
    chat_id: int | None = None,
    origin: str | None = None,
    since: int | None = None,
    until: int | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    manager: ChatManager = Depends(chat_manager),
) -> list[dict[str, Any]]:
    return await manager.search(
        q, chat_id=chat_id, origin=origin, since=since, until=until, limit=limit
    )


@router.get("/turns/{turn_id}")
async def turn_detail(turn_id: int, manager: ChatManager = Depends(chat_manager)) -> dict:
    return await manager.turn_detail(turn_id)
