"""Composition root for the conversation domain."""

from __future__ import annotations

from app.agent.llm_service import get_llm_manager
from app.agent.prompt_service import get_prompt_manager
from app.config import get_settings
from app.foundation.database_service import (
    get_annotation_repository,
    get_app_state_repository,
    get_audit_repository,
    get_chat_people_repository,
    get_chat_repository,
    get_message_query_repository,
    get_message_repository,
    get_outbox_repository,
    get_schedule_repository,
    get_sticker_repository,
    get_tool_call_repository,
    get_turn_repository,
    get_user_repository,
)
from app.foundation.events_service import get_events_manager
from app.messaging.conversation_service.models.deps import ReplyDeps
from app.messaging.conversation_service.service import ConversationManager
from app.messaging.telegram_service import get_telegram_manager
from app.mind.relationship_service import get_relationship_manager
from app.mind.social_service import get_social_manager

__all__ = ["get_conversation_manager"]


def get_conversation_manager() -> ConversationManager:
    settings = get_settings()
    deps = ReplyDeps(
        chats=get_chat_repository(),
        users=get_user_repository(),
        messages=get_message_repository(),
        queries=get_message_query_repository(),
        turns=get_turn_repository(),
        state=get_app_state_repository(),
        audit=get_audit_repository(),
        schedule=get_schedule_repository(),
        tool_calls=get_tool_call_repository(),
        people=get_chat_people_repository(),
        stickers=get_sticker_repository(),
        annotations=get_annotation_repository(),
        outbox=get_outbox_repository(),
        prompts=get_prompt_manager(),
        relationships=get_relationship_manager(),
        social=get_social_manager(),
        llm=get_llm_manager(),
        telegram=get_telegram_manager(),
        events=get_events_manager(),
        busy_reply=settings.BUSY_REPLY,
        admin_ids=settings.ADMIN_IDS,
        group_people=settings.GROUP_CONTEXT_MAX_PEOPLE,
        den_url=settings.DEN_URL,
        den_link=settings.DEN_LINK,
    )
    return ConversationManager(deps=deps)
