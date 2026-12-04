"""Messages written by the operator: send as the bot, edit and delete bot messages.

An operator message becomes a turn (source ``operator``) whose history holds the
user messages that waited for it and the operator's reply. The model sees both
in later turns.
"""

from __future__ import annotations

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.models import MessageRecord
from app.messaging.conversation_service.errors import ChatNotFound, MessageNotEditable
from app.messaging.conversation_service.functions import outbound as conversation_outbound
from app.messaging.conversation_service.models.deps import ReplyDeps

__all__ = ["delete_bot_message", "edit_bot_message", "send_as_bot"]


async def send_as_bot(
    deps: ReplyDeps,
    chat_id: int,
    text: str,
    *,
    reply_to_message_id: int | None = None,
    source: str = "operator",
) -> MessageRecord | None:
    chat = await deps.chats.get(chat_id)
    if chat is None:
        raise ChatNotFound(chat_id)
    pending = await deps.queries.pending_for_operator(chat_id, context_epoch=chat.context_epoch)
    reply_to = await deps.messages.get(reply_to_message_id) if reply_to_message_id else None
    now = now_ms()
    turn = await deps.turns.create(
        chat_id=chat_id,
        trigger_message_id=pending[-1].id if pending else None,
        context_epoch=chat.context_epoch,
        queued_at=now,
        settings_json="{}",
        source=source,
        status="succeeded",
        started_at=now,
        finished_at=now,
        output_text=text,
        history_json=deps.llm.exchange_history([m.model_text or m.text for m in pending], text),
    )
    await deps.queries.attach_to_turn([m.id for m in pending], turn.id)
    await deps.chats.update(chat_id, unread_count=0, last_read_at=now)
    await deps.audit.add("message.sent_by_operator", target_type="chat", target_id=chat_id)
    return await conversation_outbound.send_and_store(
        chat_id=chat_id,
        text=text,
        reply_to_tg=reply_to.tg_message_id if reply_to else None,
        turn_id=turn.id,
        deps=deps,
        origin="operator",
    )


async def _editable(deps: ReplyDeps, message_id: int) -> MessageRecord:
    message = await deps.messages.get(message_id)
    if message is None or message.direction != "out" or message.tg_message_id is None:
        raise MessageNotEditable(message_id)
    return message


async def edit_bot_message(deps: ReplyDeps, message_id: int, text: str) -> MessageRecord:
    message = await _editable(deps, message_id)
    await deps.telegram.edit_text(message.chat_id, message.tg_message_id, text)
    edited = await deps.messages.update_text(message_id, text=text, edited_at=now_ms())
    await deps.audit.add(
        "message.edited",
        target_type="message",
        target_id=message_id,
        detail={"previous": message.text},
    )
    deps.events.publish("message.updated", edited.model_dump(), (f"chat:{edited.chat_id}",))
    return edited


async def delete_bot_message(deps: ReplyDeps, message_id: int) -> MessageRecord:
    message = await _editable(deps, message_id)
    await deps.telegram.delete_message(message.chat_id, message.tg_message_id)
    deleted = await deps.messages.mark_deleted(message_id, deleted_at=now_ms())
    await deps.audit.add("message.deleted", target_type="message", target_id=message_id)
    deps.events.publish("message.updated", deleted.model_dump(), (f"chat:{deleted.chat_id}",))
    return deleted
