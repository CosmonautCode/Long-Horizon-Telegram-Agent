"""Composition root for persona, sampling and per-chat prompts."""

from __future__ import annotations

from pathlib import Path

from app.agent.prompt_service.models.deps import PromptDeps
from app.agent.prompt_service.models.prompt import Sampling
from app.agent.prompt_service.service import PromptManager
from app.config import get_settings
from app.foundation.database_service import (
    get_app_state_repository,
    get_audit_repository,
    get_chat_repository,
    get_prompt_version_repository,
    get_settings_repository,
)

__all__ = ["SEED_DIR", "get_prompt_manager"]

SEED_DIR = Path(__file__).resolve().parent / "seed"


def get_prompt_manager() -> PromptManager:
    settings = get_settings()
    seed_sampling = Sampling(
        temperature=settings.TEMPERATURE,
        top_p=settings.TOP_P,
        max_tokens=settings.MAX_TOKENS,
        history_turns=settings.HISTORY_TURNS,
        enable_thinking=settings.ENABLE_THINKING,
    )
    deps = PromptDeps(
        versions=get_prompt_version_repository(),
        state=get_app_state_repository(),
        chats=get_chat_repository(),
        audit=get_audit_repository(),
        legacy_settings=get_settings_repository(),
        seed_dir=SEED_DIR,
        seed_sampling=seed_sampling,
    )
    return PromptManager(deps=deps)
