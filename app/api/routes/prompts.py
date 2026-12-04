"""Prompt routes: persona and sampling versions, per-chat prompts, nudges, overrides."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends

from app.agent.prompt_service.models import (
    ChatPrompt,
    ChatPromptVersion,
    PersonaVersion,
    SamplingVersion,
)
from app.agent.prompt_service.service import PromptManager
from app.api.dependencies import prompt_manager
from app.api.schemas.chats import ChatOut
from app.api.schemas.prompts import ChatPromptIn, ChatSamplingIn, NudgeIn, PersonaIn, SamplingIn

__all__ = ["router"]

router = APIRouter(prefix="/api/v1", tags=["prompts"])


@router.get("/prompts/personas", response_model=list[PersonaVersion])
async def personas(manager: PromptManager = Depends(prompt_manager)) -> list[PersonaVersion]:
    return await manager.list_personas()


@router.post("/prompts/personas", response_model=PersonaVersion)
async def add_persona(
    body: PersonaIn, manager: PromptManager = Depends(prompt_manager)
) -> PersonaVersion:
    return await manager.add_persona(body.persona, label=body.label, activate=body.activate)


@router.get("/prompts/sampling", response_model=list[SamplingVersion])
async def sampling(manager: PromptManager = Depends(prompt_manager)) -> list[SamplingVersion]:
    return await manager.list_sampling()


@router.post("/prompts/sampling", response_model=SamplingVersion)
async def add_sampling(
    body: SamplingIn, manager: PromptManager = Depends(prompt_manager)
) -> SamplingVersion:
    return await manager.add_sampling(body.sampling, label=body.label, activate=body.activate)


@router.post("/prompts/{kind}/{version_id}/activate")
async def activate(
    kind: Literal["persona", "sampling"],
    version_id: int,
    manager: PromptManager = Depends(prompt_manager),
) -> dict[str, int]:
    return {"active": await manager.activate(kind, version_id)}


@router.post("/prompts/persona/export")
async def export_persona(manager: PromptManager = Depends(prompt_manager)) -> dict[str, str]:
    return {"file": (await manager.export_persona()).name}


@router.get("/chats/{chat_id}/prompt", response_model=list[ChatPromptVersion])
async def chat_prompts(
    chat_id: int, manager: PromptManager = Depends(prompt_manager)
) -> list[ChatPromptVersion]:
    return await manager.list_chat_prompts(chat_id)


@router.put("/chats/{chat_id}/prompt", response_model=ChatOut)
async def set_chat_prompt(
    chat_id: int, body: ChatPromptIn, manager: PromptManager = Depends(prompt_manager)
) -> ChatOut:
    prompt = ChatPrompt(mode=body.mode, text=body.text)
    return ChatOut.model_validate(await manager.set_chat_prompt(chat_id, prompt))


@router.delete("/chats/{chat_id}/prompt", response_model=ChatOut)
async def clear_chat_prompt(
    chat_id: int, manager: PromptManager = Depends(prompt_manager)
) -> ChatOut:
    return ChatOut.model_validate(await manager.clear_chat_prompt(chat_id))


@router.put("/chats/{chat_id}/nudge", response_model=ChatOut)
async def set_nudge(
    chat_id: int, body: NudgeIn, manager: PromptManager = Depends(prompt_manager)
) -> ChatOut:
    return ChatOut.model_validate(await manager.set_nudge(chat_id, body.text))


@router.put("/chats/{chat_id}/sampling", response_model=ChatOut)
async def set_chat_sampling(
    chat_id: int, body: ChatSamplingIn, manager: PromptManager = Depends(prompt_manager)
) -> ChatOut:
    chat = await manager.set_chat_sampling(chat_id, body.sampling_version_id)
    return ChatOut.model_validate(chat)
