"""Conversation controls: chat mode, stop now, leave, cancel a turn, the kill switch."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from app.api.dependencies import conversation_manager, system_manager
from app.api.schemas.chats import ChatOut
from app.api.schemas.control import KillSwitchIn, LeaveIn, ModeIn
from app.foundation.system_service.service import SystemManager
from app.messaging.conversation_service.service import ConversationManager

__all__ = ["router"]

router = APIRouter(prefix="/api/v1", tags=["control"])


@router.post("/chats/{chat_id}/mode", response_model=ChatOut)
async def set_mode(
    chat_id: int, body: ModeIn, manager: ConversationManager = Depends(conversation_manager)
) -> ChatOut:
    chat = await manager.set_mode(chat_id, body.mode, paused_until=body.paused_until)
    return ChatOut.model_validate(chat)


@router.post("/chats/{chat_id}/stop")
async def stop_now(
    chat_id: int, manager: ConversationManager = Depends(conversation_manager)
) -> dict[str, Any]:
    result = await manager.stop_now(chat_id)
    return {**result, "chat": ChatOut.model_validate(result["chat"])}


@router.post("/chats/{chat_id}/leave", response_model=ChatOut)
async def leave(
    chat_id: int, body: LeaveIn, manager: ConversationManager = Depends(conversation_manager)
) -> ChatOut:
    chat = await manager.leave(chat_id, confirm=body.confirm, goodbye=body.goodbye)
    return ChatOut.model_validate(chat)


@router.post("/turns/{turn_id}/cancel")
async def cancel_turn(
    turn_id: int, manager: ConversationManager = Depends(conversation_manager)
) -> dict[str, bool]:
    return {"cancelled": await manager.cancel_turn(turn_id)}


@router.get("/system/kill-switch")
async def kill_switch_state(system: SystemManager = Depends(system_manager)) -> dict[str, bool]:
    return {"paused": (await system.health())["bot_paused"]}


@router.put("/system/kill-switch")
async def kill_switch(
    body: KillSwitchIn, manager: ConversationManager = Depends(conversation_manager)
) -> dict[str, Any]:
    return await manager.set_bot_paused(body.paused)
