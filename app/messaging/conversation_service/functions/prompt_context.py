"""Everything a reply's system prompt needs about who and where, built once for both a real reply
and the Prompt composer, so the composer can never show something a reply would not get.
"""

from __future__ import annotations

import json

from app.agent.prompt_service.models import ActivePrompt
from app.foundation.common_service.clock import now_ms
from app.foundation.common_service.models.prompt_layers import PromptLayers
from app.foundation.common_service.models.tools import ToolContext
from app.foundation.database_service.models import ChatRecord
from app.messaging.conversation_service.functions import group_context as conversation_group
from app.messaging.conversation_service.functions import profile as conversation_profile
from app.messaging.conversation_service.models.deps import ReplyDeps

__all__ = ["PromptContext", "build"]


class PromptContext:
    """The tool context (with the sender's trust) and the prompt layers for one reply."""

    def __init__(self, tool_context: ToolContext, layers: PromptLayers):
        self.tool_context = tool_context
        self.layers = layers


async def _where(
    deps: ReplyDeps, chat: ChatRecord, sender_user_id: int | None, name: str | None, prompt
) -> str | None:
    if chat.type == "private":
        label = json.dumps(name or chat.title or "someone", ensure_ascii=False)
        handle = f" (@{chat.username})" if chat.username else ""
        return f"This is a private chat with {label}{handle}."
    return await conversation_group.build(
        chat=chat,
        sender_user_id=sender_user_id,
        people=deps.people,
        telegram=deps.telegram,
        max_people=deps.group_people,
        share_people=prompt.share_profile,
    )


async def build(
    deps: ReplyDeps,
    chat: ChatRecord,
    prompt: ActivePrompt,
    sender_user_id: int | None,
    tg_message_id: int | None = None,
) -> PromptContext:
    user = await deps.users.get(sender_user_id) if sender_user_id else None
    name = (user.first_name or user.username) if user else None
    trust, relationship = await deps.relationships.reply_context(sender_user_id, name)
    rel = await deps.relationships.get(sender_user_id) if sender_user_id else None
    level = rel.level if rel is not None and rel.enabled else None
    profile = await conversation_profile.build_profile(
        chat_id=chat.id,
        chat_type=chat.type,
        sender_user_id=sender_user_id,
        users=deps.users,
        telegram=deps.telegram,
    )
    layers = await deps.social.layers(
        chat,
        profile=profile if prompt.share_profile else None,
        where=await _where(deps, chat, sender_user_id, name, prompt),
        relationship=relationship,
    )
    context = ToolContext(
        chat_id=chat.id,
        chat_type=chat.type,
        chat_title=chat.title,
        sender_user_id=sender_user_id,
        sender_name=name,
        tg_message_id=tg_message_id,
        trust=trust,
        level=level,
        now=now_ms(),
    )
    return PromptContext(context, layers)
