"""Composition root for operations views."""

from __future__ import annotations

from app.agent.llm_service import get_llm_manager
from app.config import get_settings
from app.foundation.database_service import (
    get_app_state_repository,
    get_audit_repository,
    get_database_manager,
    get_turn_repository,
)
from app.foundation.system_service.functions import logs as _logs
from app.foundation.system_service.models.deps import SystemDeps
from app.foundation.system_service.service import SystemManager
from app.messaging.telegram_service import get_telegram_manager

__all__ = ["get_system_manager", "install_log_buffer"]


def install_log_buffer() -> None:
    _logs.install()


def get_system_manager() -> SystemManager:
    deps = SystemDeps(
        database=get_database_manager(),
        llm=get_llm_manager(),
        telegram=get_telegram_manager(),
        state=get_app_state_repository(),
        audit=get_audit_repository(),
        turns=get_turn_repository(),
        provider_base_url=get_settings().LLM_BASE_URL,
    )
    return SystemManager(deps=deps)
