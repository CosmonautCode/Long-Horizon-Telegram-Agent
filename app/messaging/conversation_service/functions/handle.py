"""The inbound pipeline: ingest, admin commands, decide, then reply or record why not."""

from __future__ import annotations

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.models import MessageRecord
from app.messaging.conversation_service.functions import admin_commands as conversation_admin
from app.messaging.conversation_service.functions import control as conversation_control
from app.messaging.conversation_service.functions import decide as conversation_decide
from app.messaging.conversation_service.functions import den_command as conversation_den
from app.messaging.conversation_service.functions import ingest as conversation_ingest
from app.messaging.conversation_service.functions import reply as conversation_reply
from app.messaging.conversation_service.functions import stickers as conversation_stickers
from app.messaging.conversation_service.models.deps import BOT_PAUSED, ReplyDeps
from app.messaging.telegram_service.models.inbound import InboundMessage

__all__ = ["handle_inbound"]


async def _context(inbound: InboundMessage, deps: ReplyDeps) -> conversation_decide.DecideContext:
    chat = await conversation_control.expire_pause(deps, inbound.chat_id)
    user = await deps.users.get(inbound.sender.id) if inbound.sender else None
    return conversation_decide.DecideContext(
        chat=chat,
        bot_paused=await deps.state.get(BOT_PAUSED) == "1",
        user_access=user.access if user else None,
        now=now_ms(),
    )


async def handle_inbound(inbound: InboundMessage, deps: ReplyDeps) -> MessageRecord | None:
    """Returns the bot reply, or ``None`` when the message is a duplicate, ignored or failed."""
    inbound = await conversation_stickers.described(deps, inbound)
    stored = await conversation_ingest.ingest(
        inbound, chats=deps.chats, users=deps.users, messages=deps.messages
    )
    if stored is None:
        return None
    topics = (f"chat:{stored.chat_id}",)
    deps.events.publish("message.created", stored.model_dump(), topics)
    if conversation_admin.is_admin_command(inbound, deps.admin_ids):
        await deps.messages.update_status(stored.id, status="ignored", ignore_reason="command")
        await conversation_admin.run(inbound, deps)
        return None
    if conversation_den.is_den_command(inbound, deps):
        await deps.messages.update_status(stored.id, status="ignored", ignore_reason="command")
        await conversation_den.run(inbound, deps)
        return None
    addressed = inbound.chat_type == "private" or inbound.mentions_bot or inbound.kind == "button"
    if addressed and inbound.kind != "joined":
        deps.relationships.observe(stored)  # queued; scoring never delays the reply
    ctx = await _context(inbound, deps)
    deps.events.publish("chat.updated", ctx.chat.model_dump(), (*topics, "chats"))
    decision = conversation_decide.decide(inbound, ctx)
    if not decision.answer:
        ignored = await deps.messages.update_status(
            stored.id, status="ignored", ignore_reason=decision.ignore_reason
        )
        deps.events.publish("message.updated", ignored.model_dump(), topics)
        if decision.ignore_reason == "manual":
            attention = {"chat_id": stored.chat_id, "reason": "manual", "message_id": stored.id}
            deps.events.publish("chat.needs_attention", attention, (*topics, "system"))
        return None
    return await conversation_reply.reply(stored, ctx.chat, inbound.message_id, deps)
