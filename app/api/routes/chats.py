"""Chat routes: list, detail, messages, read state, annotations, export, deletion, preview."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, Query, Response

from app.api.dependencies import chat_manager, conversation_manager
from app.api.schemas.chats import (
    ChatOut,
    ChatPage,
    ChatPatch,
    DeleteConfirm,
    ExportFormat,
    MessageOut,
    MessagePage,
    TagIds,
)
from app.messaging.chat_service.service import ChatFilter, ChatManager
from app.messaging.conversation_service.service import ConversationManager

__all__ = ["router"]

router = APIRouter(prefix="/api/v1/chats", tags=["chats"])


@router.get("", response_model=ChatPage)
async def list_chats(
    q: str | None = Query(default=None, max_length=100),
    type: str | None = None,
    mode: str | None = None,
    tag_id: int | None = None,
    unread: bool = False,
    has_prompt: bool = False,
    archived: Literal["no", "yes", "all"] = "no",
    limit: int = Query(default=50, ge=1, le=200),
    before: int | None = None,
    manager: ChatManager = Depends(chat_manager),
) -> ChatPage:
    archived_flag = {"no": False, "yes": True, "all": None}[archived]
    filters = ChatFilter(
        q=q,
        type=type,
        mode=mode,
        tag_id=tag_id,
        unread=unread,
        has_prompt=has_prompt,
        archived=archived_flag,
    )
    chats = await manager.list_chats(filters, limit=limit, before=before)
    cursor = chats[-1]["last_message_at"] if len(chats) == limit else None
    return ChatPage(items=[ChatOut(**c) for c in chats], next_before_last_message_at=cursor)


@router.get("/{chat_id}")
async def chat_detail(chat_id: int, manager: ChatManager = Depends(chat_manager)) -> dict:
    return await manager.chat_detail(chat_id)


@router.get("/{chat_id}/messages", response_model=MessagePage)
async def page_messages(
    chat_id: int,
    before_id: int | None = Query(default=None, ge=1),
    after_id: int | None = Query(default=None, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    manager: ChatManager = Depends(chat_manager),
) -> MessagePage:
    rows = await manager.page_messages(chat_id, before_id=before_id, after_id=after_id, limit=limit)
    cursor = rows[-1]["id"] if len(rows) == limit else None
    return MessagePage(items=[MessageOut(**m) for m in rows], next_before_id=cursor)


@router.post("/{chat_id}/read", response_model=ChatOut)
async def mark_read(chat_id: int, manager: ChatManager = Depends(chat_manager)) -> ChatOut:
    return ChatOut.model_validate(await manager.mark_read(chat_id))


@router.patch("/{chat_id}", response_model=ChatOut)
async def patch_chat(
    chat_id: int, body: ChatPatch, manager: ChatManager = Depends(chat_manager)
) -> ChatOut:
    return ChatOut.model_validate(await manager.set_chat_fields(chat_id, body.changes()))


@router.put("/{chat_id}/tags")
async def set_tags(
    chat_id: int, body: TagIds, manager: ChatManager = Depends(chat_manager)
) -> dict[str, list[int]]:
    return {"tag_ids": await manager.set_tags(chat_id, body.tag_ids)}


@router.get("/{chat_id}/export")
async def export_chat(
    chat_id: int,
    format: ExportFormat = "json",
    since: int | None = None,
    until: int | None = None,
    manager: ChatManager = Depends(chat_manager),
) -> Response:
    content, media_type, name = await manager.export_chat(chat_id, format, since=since, until=until)
    headers = {"Content-Disposition": f'attachment; filename="{name}"'}
    return Response(content=content, media_type=media_type, headers=headers)


@router.post("/{chat_id}/remove")
async def remove_chat(
    chat_id: int, body: DeleteConfirm, manager: ChatManager = Depends(chat_manager)
) -> dict[str, int | bool]:
    deleted = await manager.remove_left_chat(chat_id, body.confirm)
    return {"removed": True, "deleted_messages": deleted}


@router.post("/{chat_id}/delete-history")
async def delete_history(
    chat_id: int, body: DeleteConfirm, manager: ChatManager = Depends(chat_manager)
) -> dict[str, int]:
    return {"deleted_messages": await manager.delete_history(chat_id, body.confirm)}


@router.post("/{chat_id}/context/clear", response_model=ChatOut)
async def clear_context(
    chat_id: int, manager: ConversationManager = Depends(conversation_manager)
) -> ChatOut:
    return ChatOut.model_validate(await manager.clear_context(chat_id))


@router.get("/{chat_id}/preview")
async def preview(
    chat_id: int, manager: ConversationManager = Depends(conversation_manager)
) -> dict[str, Any]:
    return await manager.preview_instructions(chat_id)
