"""Hard deletion of a chat's history, or of a whole chat the bot has left. Both need a typed
confirmation."""

from __future__ import annotations

from app.messaging.chat_service.errors import ChatNotLeft, ConfirmationMismatch
from app.messaging.chat_service.functions import browse as chat_browse
from app.messaging.chat_service.models.deps import ChatDeps

__all__ = ["delete_history", "remove_left_chat"]


def _check(chat, confirm: str) -> None:
    accepted = {str(chat.id), (chat.title or "").strip()}
    if confirm.strip() not in accepted - {""}:
        raise ConfirmationMismatch("type the chat title or id to confirm")


async def remove_left_chat(deps: ChatDeps, chat_id: int, confirm: str) -> int:
    """Delete a chat the bot has left, with all its messages. Returns the message count."""
    chat = await chat_browse.get_chat(deps, chat_id)
    if chat.left_at is None:
        raise ChatNotLeft("the bot is still in this chat; leave it first")
    _check(chat, confirm)
    deleted = await deps.chats.remove(chat_id)
    await deps.audit.add("chat.removed_from_console", target_type="chat", target_id=chat_id,
                         detail={"title": chat.title, "messages": deleted})  # fmt: skip
    deps.events.publish("chat.removed", {"id": chat_id}, ("chats", "system"))
    return deleted


async def delete_history(deps: ChatDeps, chat_id: int, confirm: str) -> int:
    """``confirm`` must be the chat title or the chat id. Returns the deleted message count."""
    chat = await chat_browse.get_chat(deps, chat_id)
    _check(chat, confirm)
    deleted = await deps.chats.delete_history(chat_id)
    await deps.audit.add(
        "chat.history_deleted", target_type="chat", target_id=chat_id, detail={"messages": deleted}
    )
    return deleted
