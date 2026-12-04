"""Operator annotations: notes, archive, profile sharing, tags, feedback, canned replies."""

from __future__ import annotations

from typing import Any

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.models import ChatRecord
from app.messaging.chat_service.functions import browse as chat_browse
from app.messaging.chat_service.models.deps import ChatDeps

__all__ = ["set_chat_fields", "set_feedback", "set_tags"]

_FLAGS = ("notes", "share_profile", "archived", "outreach_direct")


async def set_chat_fields(deps: ChatDeps, chat_id: int, changes: dict[str, Any]) -> ChatRecord:
    """Apply ``notes``, ``share_profile``, ``archived`` and ``outreach_direct`` (bools) from
    ``changes``."""
    await chat_browse.get_chat(deps, chat_id)
    fields: dict[str, object] = {}
    if "notes" in changes:
        fields["notes"] = changes["notes"] or None
    if "share_profile" in changes:
        fields["share_profile"] = int(bool(changes["share_profile"]))
    if "outreach_direct" in changes:
        fields["outreach_direct"] = int(bool(changes["outreach_direct"]))
    if "archived" in changes:
        fields["archived_at"] = now_ms() if changes["archived"] else None
    chat = await deps.chats.update(chat_id, **fields) if fields else await deps.chats.get(chat_id)
    await deps.audit.add(
        "chat.updated",
        target_type="chat",
        target_id=chat_id,
        detail={k: changes[k] for k in _FLAGS if k in changes and k != "notes"},
    )
    deps.events.publish("chat.updated", chat.model_dump(), (f"chat:{chat_id}", "chats"))
    return chat


async def set_tags(deps: ChatDeps, chat_id: int, tag_ids: list[int]) -> list[int]:
    await chat_browse.get_chat(deps, chat_id)
    await deps.annotations.set_chat_tags(chat_id, sorted(set(tag_ids)))
    return sorted(set(tag_ids))


async def set_feedback(deps: ChatDeps, message_id: int, score: int) -> int:
    if score not in (-1, 0, 1):
        raise ValueError("score must be -1, 0 or 1")
    await deps.annotations.set_feedback(message_id, "operator", score)
    await deps.audit.add(
        "message.rated", target_type="message", target_id=message_id, detail={"score": score}
    )
    return score
