"""Per-chat behaviour: system prompt versions, one-shot nudges and sampling overrides."""

from __future__ import annotations

from app.agent.prompt_service.models.deps import PromptDeps
from app.agent.prompt_service.models.prompt import ChatPrompt
from app.agent.prompt_service.models.versions import ChatPromptVersion
from app.foundation.database_service.errors import RecordNotFound
from app.foundation.database_service.models import ChatRecord

__all__ = [
    "clear_chat_prompt",
    "clear_nudge",
    "list_chat_prompts",
    "set_chat_prompt",
    "set_chat_sampling",
    "set_nudge",
]


async def set_chat_prompt(deps: PromptDeps, chat_id: int, prompt: ChatPrompt) -> ChatRecord:
    row = await deps.versions.add_chat_prompt(chat_id=chat_id, mode=prompt.mode, text=prompt.text)
    chat = await deps.chats.update(chat_id, chat_prompt_id=row["id"])
    await deps.audit.add(
        "chat.prompt_set",
        target_type="chat",
        target_id=chat_id,
        detail={"version": row["id"], "mode": prompt.mode},
    )
    return chat


async def clear_chat_prompt(deps: PromptDeps, chat_id: int) -> ChatRecord:
    chat = await deps.chats.update(chat_id, chat_prompt_id=None)
    await deps.audit.add("chat.prompt_cleared", target_type="chat", target_id=chat_id)
    return chat


async def list_chat_prompts(deps: PromptDeps, chat_id: int) -> list[ChatPromptVersion]:
    chat = await deps.chats.get(chat_id)
    counts = await deps.versions.turn_counts("chat")
    return [
        ChatPromptVersion(
            **row,
            active=bool(chat and chat.chat_prompt_id == row["id"]),
            turns=counts.get(row["id"], 0),
        )
        for row in await deps.versions.list("chat", chat_id=chat_id)
    ]


async def set_nudge(deps: PromptDeps, chat_id: int, text: str) -> ChatRecord:
    chat = await deps.chats.update(chat_id, nudge_text=text.strip() or None)
    await deps.audit.add("chat.nudge_set", target_type="chat", target_id=chat_id)
    return chat


async def clear_nudge(deps: PromptDeps, chat_id: int) -> ChatRecord:
    """Called after a succeeded turn used the nudge, or by the operator."""
    return await deps.chats.update(chat_id, nudge_text=None)


async def set_chat_sampling(deps: PromptDeps, chat_id: int, version_id: int | None) -> ChatRecord:
    if version_id is not None and await deps.versions.get("sampling", version_id) is None:
        raise RecordNotFound(f"sampling version {version_id} not found")
    chat = await deps.chats.update(chat_id, sampling_version_id=version_id)
    await deps.audit.add(
        "chat.sampling_set", target_type="chat", target_id=chat_id, detail={"version": version_id}
    )
    return chat
