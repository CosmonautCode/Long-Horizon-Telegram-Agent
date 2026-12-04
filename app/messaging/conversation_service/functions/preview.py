"""The Prompt composer: exactly what the model would be told for a reply in a chat.

It uses the same ``prompt_context.build`` and ``compose_layers`` as a real reply, so it can
never show something a reply would not get. Nothing is sent to the model or stored.
"""

from __future__ import annotations

from typing import Any

from app.messaging.conversation_service.errors import ChatNotFound
from app.messaging.conversation_service.functions import prompt_context as conversation_prompt
from app.messaging.conversation_service.models.deps import ReplyDeps

__all__ = ["compose", "preview_instructions"]

_RECENT_MESSAGES = 12


async def compose(
    deps: ReplyDeps,
    chat_id: int,
    *,
    user_id: int | None,
    text: str = "",
    latest_sender: bool = False,
) -> dict[str, Any]:
    """``user_id=None`` with ``latest_sender=False`` composes for a person Yeena never met."""
    chat = await deps.chats.get(chat_id)
    if chat is None:
        raise ChatNotFound(chat_id)
    if latest_sender:
        latest = await deps.queries.latest_inbound(chat_id)
        user_id = latest.sender_user_id if latest else None
    prompt = await deps.prompts.active(chat)
    built = await conversation_prompt.build(deps, chat, prompt, user_id)
    composed = deps.llm.compose_instructions(prompt, built.layers, built.tool_context)
    recent = await deps.messages.page(chat_id, limit=_RECENT_MESSAGES)
    return {
        "chat": {"id": chat.id, "title": chat.title, "type": chat.type},
        "user_id": user_id,
        "text": composed.text,
        "chars": len(composed.text),
        "estimated_tokens": composed.tokens,
        "layers": [layer.model_dump() for layer in composed.layers],
        "history_turns": prompt.sampling.history_turns,
        "recent_messages": [
            {"direction": m.direction, "text": m.text, "sent_at": m.sent_at}
            for m in reversed(recent)
        ],
        "new_message": text,
        "tools": deps.llm.tool_names(built.tool_context),
        "level": built.tool_context.level,
        "persona_version_id": prompt.persona_version_id,
        "sampling_version_id": prompt.sampling_version_id,
        "chat_prompt": prompt.chat_prompt.model_dump() if prompt.chat_prompt else None,
        "nudge": prompt.nudge,
        "share_profile": prompt.share_profile,
        "sampling": prompt.sampling.model_dump(),
    }


async def preview_instructions(deps: ReplyDeps, chat_id: int) -> dict[str, Any]:
    """The next reply's prompt, as if from the chat's latest sender."""
    return await compose(deps, chat_id, user_id=None, latest_sender=True)
