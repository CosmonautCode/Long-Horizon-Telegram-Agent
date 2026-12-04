"""Resolve the effective prompt: global versions, then the chat's overrides."""

from __future__ import annotations

from datetime import UTC, datetime

from app.agent.prompt_service.errors import PromptNotSeeded
from app.agent.prompt_service.models.deps import ACTIVE_PERSONA, ACTIVE_SAMPLING, PromptDeps
from app.agent.prompt_service.models.prompt import ActivePrompt, ChatPrompt, Persona, Sampling
from app.foundation.database_service.models import ChatRecord

__all__ = ["VARIABLES", "load", "render"]

VARIABLES = ("{chat_title}", "{chat_type}", "{today}")


def render(text: str, chat: ChatRecord | None) -> str:
    """Fill ``{chat_title}``, ``{chat_type}`` and ``{today}``. Other braces stay as typed."""
    values = {
        "{chat_title}": (chat.title if chat else None) or "this chat",
        "{chat_type}": chat.type if chat else "private",
        "{today}": datetime.now(UTC).strftime("%Y-%m-%d"),
    }
    for name, value in values.items():
        text = text.replace(name, value)
    return text


async def _pointer(deps: PromptDeps, key: str) -> int:
    value = await deps.state.get(key)
    if value is None:
        raise PromptNotSeeded("persona or sampling is missing; run ensure_seeded first")
    return int(value)


async def load(deps: PromptDeps, chat: ChatRecord | None = None) -> ActivePrompt:
    persona_id = await _pointer(deps, ACTIVE_PERSONA)
    sampling_id = (chat.sampling_version_id if chat else None) or await _pointer(
        deps, ACTIVE_SAMPLING
    )
    persona_row = await deps.versions.get("persona", persona_id)
    sampling_row = await deps.versions.get("sampling", sampling_id)
    if persona_row is None or sampling_row is None:
        raise PromptNotSeeded(f"version {persona_id}/{sampling_id} is missing")
    chat_prompt = None
    if chat and chat.chat_prompt_id:
        row = await deps.versions.get("chat", chat.chat_prompt_id)
        if row is not None:
            chat_prompt = ChatPrompt(id=row["id"], mode=row["mode"], text=render(row["text"], chat))
    return ActivePrompt(
        persona=Persona(name=persona_row["name"], text=render(persona_row["text"], chat)),
        sampling=Sampling.model_validate_json(sampling_row["json"]),
        persona_version_id=persona_id,
        sampling_version_id=sampling_id,
        chat_prompt=chat_prompt,
        nudge=chat.nudge_text if chat else None,
        share_profile=chat.share_profile if chat else True,
    )
