"""Operator messages: send as the bot, edit/delete, AI drafts, schedules, ratings."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from app.api.dependencies import chat_manager, conversation_manager
from app.api.schemas.chats import MessageOut
from app.api.schemas.control import DraftIn, FeedbackIn, MessageEditIn, ScheduleIn, SendIn
from app.messaging.chat_service.service import ChatManager
from app.messaging.conversation_service.service import ConversationManager

__all__ = ["router"]

router = APIRouter(prefix="/api/v1", tags=["operator"])


@router.post("/chats/{chat_id}/messages", response_model=MessageOut | None)
async def send_as_bot(
    chat_id: int, body: SendIn, manager: ConversationManager = Depends(conversation_manager)
) -> MessageOut | None:
    message = await manager.send_as_bot(
        chat_id, body.text, reply_to_message_id=body.reply_to_message_id
    )
    return MessageOut.model_validate(message) if message else None


@router.patch("/messages/{message_id}", response_model=MessageOut)
async def edit_message(
    message_id: int,
    body: MessageEditIn,
    manager: ConversationManager = Depends(conversation_manager),
) -> MessageOut:
    return MessageOut.model_validate(await manager.edit_bot_message(message_id, body.text))


@router.delete("/messages/{message_id}", response_model=MessageOut)
async def delete_message(
    message_id: int, manager: ConversationManager = Depends(conversation_manager)
) -> MessageOut:
    return MessageOut.model_validate(await manager.delete_bot_message(message_id))


@router.post("/chats/{chat_id}/drafts")
async def draft_reply(
    chat_id: int, body: DraftIn, manager: ConversationManager = Depends(conversation_manager)
) -> dict[str, Any]:
    turn = await manager.draft_reply(chat_id, trigger_message_id=body.trigger_message_id)
    return turn.model_dump(exclude={"history_json", "settings_json"})


@router.post("/messages/{message_id}/feedback")
async def rate_message(
    message_id: int, body: FeedbackIn, manager: ChatManager = Depends(chat_manager)
) -> dict[str, int]:
    return {"score": await manager.set_feedback(message_id, body.score)}


@router.get("/scheduled")
async def list_scheduled(
    chat_id: int | None = None, manager: ChatManager = Depends(chat_manager)
) -> list[dict[str, Any]]:
    return await manager.list_scheduled(chat_id)


@router.post("/chats/{chat_id}/scheduled")
async def schedule(
    chat_id: int, body: ScheduleIn, manager: ConversationManager = Depends(conversation_manager)
) -> dict[str, Any]:
    return await manager.schedule(chat_id, body.text, body.send_at)


@router.delete("/scheduled/{item_id}")
async def cancel_scheduled(
    item_id: int, manager: ChatManager = Depends(chat_manager)
) -> dict[str, Any]:
    return await manager.cancel_scheduled(item_id)
