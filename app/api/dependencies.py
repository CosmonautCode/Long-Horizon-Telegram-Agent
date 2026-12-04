"""FastAPI dependency getters. Each one calls a package composition root."""

from __future__ import annotations

from app.agent.llm_service import get_llm_manager
from app.agent.llm_service.service import LlmManager
from app.agent.prompt_service import get_prompt_manager
from app.agent.prompt_service.service import PromptManager
from app.agent.tool_service import get_tool_manager
from app.agent.tool_service.service import ToolManager
from app.foundation.database_service import get_database_manager
from app.foundation.database_service.service import DatabaseManager
from app.foundation.events_service import get_events_manager
from app.foundation.events_service.service import EventsManager
from app.foundation.system_service import get_system_manager
from app.foundation.system_service.service import SystemManager
from app.insight.analytics_service import get_analytics_manager
from app.insight.analytics_service.service import AnalyticsManager
from app.insight.insight_service import get_insight_manager
from app.insight.insight_service.service import InsightManager
from app.messaging.chat_service import get_chat_manager
from app.messaging.chat_service.service import ChatManager
from app.messaging.conversation_service import get_conversation_manager
from app.messaging.conversation_service.service import ConversationManager
from app.messaging.telegram_service import get_telegram_manager
from app.messaging.telegram_service.service import TelegramManager
from app.messaging.user_service import get_user_manager
from app.messaging.user_service.service import UserManager
from app.mind.memory_service import get_memory_manager
from app.mind.memory_service.service import MemoryManager
from app.mind.relationship_service import get_relationship_manager
from app.mind.relationship_service.service import RelationshipManager
from app.mind.social_service import get_social_manager
from app.mind.social_service.service import SocialManager

__all__ = [
    "analytics_manager",
    "chat_manager",
    "conversation_manager",
    "database_manager",
    "events_manager",
    "insight_manager",
    "llm_manager",
    "memory_manager",
    "prompt_manager",
    "relationship_manager",
    "social_manager",
    "system_manager",
    "telegram_manager",
    "tool_manager",
    "user_manager",
]


def database_manager() -> DatabaseManager:
    return get_database_manager()


def events_manager() -> EventsManager:
    return get_events_manager()


def conversation_manager() -> ConversationManager:
    return get_conversation_manager()


def chat_manager() -> ChatManager:
    return get_chat_manager()


def llm_manager() -> LlmManager:
    return get_llm_manager()


def telegram_manager() -> TelegramManager:
    return get_telegram_manager()


def prompt_manager() -> PromptManager:
    return get_prompt_manager()


def analytics_manager() -> AnalyticsManager:
    return get_analytics_manager()


def user_manager() -> UserManager:
    return get_user_manager()


def memory_manager() -> MemoryManager:
    return get_memory_manager()


def system_manager() -> SystemManager:
    return get_system_manager()


def insight_manager() -> InsightManager:
    return get_insight_manager()


def tool_manager() -> ToolManager:
    return get_tool_manager()


def relationship_manager() -> RelationshipManager:
    return get_relationship_manager()


def social_manager() -> SocialManager:
    return get_social_manager()
