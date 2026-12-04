"""Stop and steer conversations: chat modes, timed pauses, stop now, leave, kill switch."""

from __future__ import annotations

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.models import ChatRecord
from app.foundation.database_service.service import RecordNotFound
from app.messaging.conversation_service.errors import ChatNotFound, ConfirmationMismatch
from app.messaging.conversation_service.models.deps import BOT_PAUSED, ReplyDeps

__all__ = [
    "MODES",
    "cancel_active",
    "expire_pause",
    "leave",
    "set_bot_paused",
    "set_mode",
    "stop_now",
]

MODES = frozenset({"active", "paused", "manual", "stopped"})


def _publish(deps: ReplyDeps, chat: ChatRecord) -> ChatRecord:
    deps.events.publish("chat.updated", chat.model_dump(), (f"chat:{chat.id}", "chats", "system"))
    return chat


async def _update(deps: ReplyDeps, chat_id: int, **fields: object) -> ChatRecord:
    try:
        return await deps.chats.update(chat_id, **fields)
    except RecordNotFound as err:
        raise ChatNotFound(chat_id) from err


async def expire_pause(deps: ReplyDeps, chat_id: int) -> ChatRecord:
    """Return the chat, switching a timed pause that has ended back to ``active``."""
    chat = await deps.chats.get(chat_id)
    if chat is None:
        raise ChatNotFound(chat_id)
    if chat.mode == "paused" and chat.paused_until is not None and chat.paused_until <= now_ms():
        chat = _publish(deps, await _update(deps, chat_id, mode="active", paused_until=None))
    return chat


async def set_mode(
    deps: ReplyDeps, chat_id: int, mode: str, *, paused_until: int | None = None
) -> ChatRecord:
    if mode not in MODES:
        raise ValueError(f"unknown chat mode: {mode}")
    until = paused_until if mode == "paused" else None
    chat = await _update(deps, chat_id, mode=mode, paused_until=until)
    await deps.audit.add(
        f"chat.{mode}", target_type="chat", target_id=chat_id, detail={"until": until}
    )
    return _publish(deps, chat)


async def cancel_active(deps: ReplyDeps, chat_id: int | None) -> list[int]:
    """Cancel every queued or running turn (of one chat, or of all chats)."""
    cancelled = []
    for turn in await deps.turns.active(chat_id):
        if deps.llm.cancel(str(turn.id)):
            cancelled.append(turn.id)
    return cancelled


async def stop_now(deps: ReplyDeps, chat_id: int) -> dict[str, object]:
    """Cancel the running reply and pause the chat until an operator resumes it."""
    cancelled = await cancel_active(deps, chat_id)
    chat = await set_mode(deps, chat_id, "paused")
    await deps.audit.add(
        "chat.stop_now", target_type="chat", target_id=chat_id, detail={"cancelled": cancelled}
    )
    return {"chat": chat, "cancelled_turns": cancelled}


async def leave(deps: ReplyDeps, chat_id: int, goodbye: str | None, confirm: str) -> ChatRecord:
    """Optional goodbye, then the bot leaves the group and the chat is ``stopped``.

    ``confirm`` must be the chat title or id.
    """
    chat = await deps.chats.get(chat_id)
    if chat is None:
        raise ChatNotFound(chat_id)
    if confirm.strip() not in {str(chat.id), (chat.title or "").strip()} - {""}:
        raise ConfirmationMismatch("type the chat title or id to confirm")
    await cancel_active(deps, chat_id)
    if goodbye and goodbye.strip():
        await deps.telegram.send_text(chat_id, goodbye.strip())
    await deps.telegram.leave_chat(chat_id)
    chat = await _update(deps, chat_id, mode="stopped", paused_until=None, left_at=now_ms())
    await deps.audit.add("chat.left", target_type="chat", target_id=chat_id)
    return _publish(deps, chat)


async def set_bot_paused(deps: ReplyDeps, paused: bool) -> dict[str, object]:
    """The global kill switch. Turning it on also cancels every running reply."""
    await deps.state.set(BOT_PAUSED, "1" if paused else "0")
    cancelled = await cancel_active(deps, None) if paused else []
    await deps.audit.add("bot.paused" if paused else "bot.resumed", detail={"cancelled": cancelled})
    state = {"bot_paused": paused, "cancelled_turns": cancelled}
    deps.events.publish("system.status", state, ("system",))
    return state
