"""Social memory routes: Prompt composer, soul, diary, to-do lists, aliases, memory settings."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from app.agent.llm_service.service import LlmManager
from app.api.dependencies import conversation_manager, llm_manager, social_manager
from app.api.schemas.social import (
    AliasIn,
    ComposeIn,
    DiaryWriteIn,
    SoulDecisionIn,
    SoulIn,
    StickerEnabledIn,
    StickerNoteIn,
    StickerPackDescriptionIn,
    StickerPackIn,
    TodoIn,
    TodoOrderIn,
    TodoPatch,
)
from app.messaging.conversation_service.service import ConversationManager
from app.mind.social_service.service import MemorySettings, SocialManager

__all__ = ["router"]

router = APIRouter(prefix="/api/v1", tags=["social"])
Social = SocialManager


@router.post("/composer")
async def composer(
    body: ComposeIn, manager: ConversationManager = Depends(conversation_manager)
) -> dict[str, Any]:
    return await manager.compose_prompt(body.chat_id, user_id=body.user_id, text=body.text)


@router.get("/soul")
async def soul(manager: Social = Depends(social_manager)) -> dict[str, Any]:
    return await manager.soul()


@router.post("/soul")
async def add_soul(body: SoulIn, manager: Social = Depends(social_manager)) -> dict[str, Any]:
    return await manager.add_soul(body.text)


@router.put("/soul/{entry_id}")
async def decide_soul(
    entry_id: int, body: SoulDecisionIn, manager: Social = Depends(social_manager)
) -> dict[str, Any]:
    return await manager.decide_soul(entry_id, body.status)


@router.get("/diary")
async def diary(
    chat_id: int | None = None,
    limit: int = Query(default=200, ge=1, le=1000),
    manager: Social = Depends(social_manager),
) -> list[dict[str, Any]]:
    return await manager.diary(chat_id, limit)


@router.delete("/diary/{entry_id}")
async def delete_diary(entry_id: int, manager: Social = Depends(social_manager)) -> dict:
    await manager.delete_diary(entry_id)
    return {"deleted": True}


@router.post("/diary/write")
async def write_diary(
    body: DiaryWriteIn,
    manager: Social = Depends(social_manager),
    llm: LlmManager = Depends(llm_manager),
) -> dict[str, int]:
    return {"written": await manager.write_diary_now(body.chat_id, llm)}


@router.post("/memory/selfcare")
async def selfcare(
    manager: Social = Depends(social_manager), llm: LlmManager = Depends(llm_manager)
) -> dict[str, int]:
    return {"summaries": await manager.run_selfcare(llm)}


@router.get("/todos")
async def todos(
    scope: str = "global", chat_id: int | None = None, manager: Social = Depends(social_manager)
) -> list[dict[str, Any]]:
    return await manager.todos(scope, chat_id)


@router.post("/todos")
async def add_todo(body: TodoIn, manager: Social = Depends(social_manager)) -> dict[str, Any]:
    return await manager.add_todo(body.scope, body.chat_id, body.text)


@router.put("/todos/order")
async def reorder_todos(body: TodoOrderIn, manager: Social = Depends(social_manager)) -> dict:
    await manager.reorder_todos(body.ids)
    return {"ok": True}


@router.patch("/todos/{item_id}")
async def update_todo(
    item_id: int, body: TodoPatch, manager: Social = Depends(social_manager)
) -> dict[str, Any]:
    return await manager.update_todo(item_id, body.model_dump())


@router.delete("/todos/{item_id}")
async def delete_todo(item_id: int, manager: Social = Depends(social_manager)) -> dict:
    await manager.delete_todo(item_id)
    return {"deleted": True}


@router.get("/people/{user_id}/aliases")
async def aliases(user_id: int, manager: Social = Depends(social_manager)) -> list[str]:
    return await manager.aliases(user_id)


@router.post("/people/{user_id}/aliases")
async def add_alias(
    user_id: int, body: AliasIn, manager: Social = Depends(social_manager)
) -> list[str]:
    return await manager.add_alias(user_id, body.alias)


@router.delete("/people/{user_id}/aliases/{alias}")
async def remove_alias(
    user_id: int, alias: str, manager: Social = Depends(social_manager)
) -> list[str]:
    return await manager.remove_alias(user_id, alias)


@router.get("/stickers")
async def stickers(
    manager: ConversationManager = Depends(conversation_manager),
) -> list[dict[str, Any]]:
    return await manager.stickers()


@router.post("/stickers/packs")
async def add_sticker_pack(
    body: StickerPackIn, manager: ConversationManager = Depends(conversation_manager)
) -> dict[str, int]:
    return {"added": await manager.add_sticker_pack(body.name, body.enable)}


@router.put("/stickers/{file_unique_id}")
async def set_sticker(
    file_unique_id: str,
    body: StickerEnabledIn,
    manager: ConversationManager = Depends(conversation_manager),
) -> dict[str, bool]:
    return {"updated": await manager.set_sticker_enabled(file_unique_id, body.enabled)}


@router.put("/stickers/{file_unique_id}/note")
async def set_sticker_note(
    file_unique_id: str,
    body: StickerNoteIn,
    manager: ConversationManager = Depends(conversation_manager),
) -> dict[str, bool]:
    return {"updated": await manager.set_sticker_note(file_unique_id, body.note)}


@router.put("/sticker-packs/{set_name}")
async def describe_sticker_pack(
    set_name: str,
    body: StickerPackDescriptionIn,
    manager: ConversationManager = Depends(conversation_manager),
) -> dict[str, bool]:
    await manager.describe_sticker_pack(set_name, body.description)
    return {"updated": True}


@router.get("/memory/settings", response_model=MemorySettings)
async def memory_settings(manager: Social = Depends(social_manager)) -> MemorySettings:
    return await manager.settings()


@router.put("/memory/settings", response_model=MemorySettings)
async def save_memory_settings(
    body: MemorySettings, manager: Social = Depends(social_manager)
) -> MemorySettings:
    return await manager.save_settings(body)
