"""PromptManager facade: versioned persona and sampling, and per-chat behaviour."""

from __future__ import annotations

from pathlib import Path

from app.agent.prompt_service.errors import InvalidSeed, PromptError, PromptNotSeeded
from app.agent.prompt_service.functions import active as prompt_active
from app.agent.prompt_service.functions import chat_prompts as prompt_chat
from app.agent.prompt_service.functions import export as prompt_export
from app.agent.prompt_service.functions import seed as prompt_seed
from app.agent.prompt_service.functions import versions as prompt_versions
from app.agent.prompt_service.models.deps import PromptDeps
from app.agent.prompt_service.models.prompt import ActivePrompt, ChatPrompt, Persona, Sampling
from app.agent.prompt_service.models.versions import (
    ChatPromptVersion,
    PersonaVersion,
    SamplingVersion,
)
from app.foundation.database_service.models import ChatRecord

__all__ = ["InvalidSeed", "PromptError", "PromptManager", "PromptNotSeeded"]


class PromptManager:
    """Orchestrates prompt versions and per-chat behaviour; stateless."""

    def __init__(self, *, deps: PromptDeps):
        self._deps = deps

    async def ensure_seeded(self) -> bool:
        return await prompt_seed.ensure_seeded(self._deps)

    async def active(self, chat: ChatRecord | None = None) -> ActivePrompt:
        return await prompt_active.load(self._deps, chat)

    async def list_personas(self) -> list[PersonaVersion]:
        return await prompt_versions.list_personas(self._deps)

    async def add_persona(
        self, persona: Persona, *, label: str | None = None, activate: bool = False
    ) -> PersonaVersion:
        return await prompt_versions.add_persona(self._deps, persona, label, make_active=activate)

    async def update_persona(self, persona: Persona) -> PersonaVersion:
        """Create a version and make it active at once."""
        return await prompt_versions.add_persona(self._deps, persona, None, make_active=True)

    async def list_sampling(self) -> list[SamplingVersion]:
        return await prompt_versions.list_sampling(self._deps)

    async def add_sampling(
        self, sampling: Sampling, *, label: str | None = None, activate: bool = False
    ) -> SamplingVersion:
        return await prompt_versions.add_sampling(self._deps, sampling, label, make_active=activate)

    async def update_sampling(self, sampling: Sampling) -> SamplingVersion:
        return await prompt_versions.add_sampling(self._deps, sampling, None, make_active=True)

    async def activate(self, kind: str, version_id: int) -> int:
        return await prompt_versions.activate(self._deps, kind, version_id)

    async def set_chat_prompt(self, chat_id: int, prompt: ChatPrompt) -> ChatRecord:
        return await prompt_chat.set_chat_prompt(self._deps, chat_id, prompt)

    async def clear_chat_prompt(self, chat_id: int) -> ChatRecord:
        return await prompt_chat.clear_chat_prompt(self._deps, chat_id)

    async def list_chat_prompts(self, chat_id: int) -> list[ChatPromptVersion]:
        return await prompt_chat.list_chat_prompts(self._deps, chat_id)

    async def set_nudge(self, chat_id: int, text: str) -> ChatRecord:
        return await prompt_chat.set_nudge(self._deps, chat_id, text)

    async def clear_nudge(self, chat_id: int) -> ChatRecord:
        return await prompt_chat.clear_nudge(self._deps, chat_id)

    async def set_chat_sampling(self, chat_id: int, version_id: int | None) -> ChatRecord:
        return await prompt_chat.set_chat_sampling(self._deps, chat_id, version_id)

    async def export_persona(self) -> Path:
        return await prompt_export.export_persona(self._deps)
