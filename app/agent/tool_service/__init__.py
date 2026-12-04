"""Composition root for model tools: every domain that owns tools is a source."""

from __future__ import annotations

from app.agent.tool_service.service import ToolManager
from app.agent.toolbox_service import get_toolbox_manager
from app.foundation.database_service import (
    get_audit_repository,
    get_settings_repository,
    get_tool_call_repository,
)
from app.messaging.chat_service import get_chat_manager
from app.mind.memory_service import get_memory_manager
from app.mind.relationship_service import get_relationship_manager
from app.mind.social_service import get_social_manager

__all__ = ["get_tool_manager"]


def get_tool_manager() -> ToolManager:
    return ToolManager(
        sources=[
            get_memory_manager(),
            get_chat_manager(),
            get_relationship_manager(),
            get_social_manager(),
            get_toolbox_manager(),
        ],
        settings=get_settings_repository(),
        calls=get_tool_call_repository(),
        audit=get_audit_repository(),
    )
