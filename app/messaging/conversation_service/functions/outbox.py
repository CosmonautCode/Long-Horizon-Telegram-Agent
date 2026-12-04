"""The Outbox (plan 07): messages Yeena wants to send to another chat, waiting for the operator.

``deliver`` sends one item and stores it as an outbound message in the target chat, so later
turns there see it in history. Items left pending for a day expire when the Outbox is read.
"""

from __future__ import annotations

from typing import Any

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.repositories.messages import NewMessage
from app.messaging.conversation_service.errors import OutboxItemNotFound, OutboxItemNotPending
from app.messaging.conversation_service.models.deps import ReplyDeps
from app.messaging.telegram_service.service import TelegramServiceError

__all__ = ["EXPIRE_MS", "announce", "approve", "deliver", "listing", "reject"]

EXPIRE_MS = 86_400_000
_TOPICS = ("outbox",)


def announce(deps: ReplyDeps, item_id: int) -> None:
    deps.events.publish("outbox.changed", {"id": item_id}, _TOPICS)


async def _pending(deps: ReplyDeps, item_id: int) -> dict[str, Any]:
    item = await deps.outbox.get(item_id)
    if item is None:
        raise OutboxItemNotFound(f"no Outbox item {item_id}")
    if item["status"] != "pending":
        raise OutboxItemNotPending(f"Outbox item {item_id} is already {item['status']}")
    return item


async def deliver(deps: ReplyDeps, item_id: int, text: str | None = None) -> dict[str, Any]:
    """Send a pending item now. A Telegram refusal marks it ``failed``; nothing is raised."""
    item = await _pending(deps, item_id)
    body = text or item["text"]
    try:
        ids = await deps.telegram.send_text(item["target_chat_id"], body)
    except TelegramServiceError as err:
        error = str(err)[:300]
        await deps.outbox.decide(item_id, "failed", error=error)
        await deps.audit.add("outreach.failed", target_type="chat",
                             target_id=item["target_chat_id"], detail={"error": error})  # fmt: skip
        announce(deps, item_id)
        return {**item, "status": "failed", "error": error}
    now = now_ms()
    stored = await deps.messages.insert(
        NewMessage(
            chat_id=item["target_chat_id"], direction="out", origin="bot", text=body,
            status="sent", sent_at=now, recorded_at=now, tg_message_id=ids[0] if ids else None,
        )
    )  # fmt: skip
    if stored is not None:
        topic = f"chat:{item['target_chat_id']}"
        deps.events.publish("message.created", stored.model_dump(), (topic,))
    await deps.outbox.decide(item_id, "sent", tg_message_id=ids[0] if ids else None, text=text)
    await deps.audit.add("outreach.sent", target_type="chat", target_id=item["target_chat_id"],
                         detail={"outbox_id": item_id})  # fmt: skip
    announce(deps, item_id)
    return {**item, "status": "sent", "text": body}


async def listing(
    deps: ReplyDeps, status: str | None, target_chat_id: int | None, limit: int
) -> list[dict[str, Any]]:
    if await deps.outbox.expire(now_ms() - EXPIRE_MS):
        announce(deps, 0)
    return await deps.outbox.list(status=status, target_chat_id=target_chat_id, limit=limit)


async def approve(deps: ReplyDeps, item_id: int, text: str | None = None) -> dict[str, Any]:
    """Send it, with the operator's edit when given."""
    await deps.audit.add("outreach.approved", target_type="outbox", target_id=item_id,
                         detail={"edited": text is not None})  # fmt: skip
    return await deliver(deps, item_id, text.strip() if text else None)


async def reject(deps: ReplyDeps, item_id: int) -> dict[str, Any]:
    item = await _pending(deps, item_id)
    await deps.outbox.decide(item_id, "rejected")
    await deps.audit.add("outreach.rejected", target_type="outbox", target_id=item_id)
    announce(deps, item_id)
    return {**item, "status": "rejected"}
