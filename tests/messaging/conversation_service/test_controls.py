"""Stop and steer conversations: modes, pauses, stop now, kill switch, operator messages."""

import asyncio

import pytest

from app.config import get_settings
from app.foundation.common_service.clock import now_ms
from app.foundation.database_service import (
    get_audit_repository,
    get_chat_repository,
    get_message_repository,
    get_turn_repository,
    get_user_repository,
)
from app.foundation.events_service.functions import hub
from app.messaging.conversation_service import get_conversation_manager
from app.messaging.conversation_service.errors import ConfirmationMismatch, MessageNotEditable
from app.messaging.telegram_service.models import ChatMembership, InboundMessage, Sender

ALEX = Sender(id=7, username="alex", first_name="Alex")
GROUP = -100


def _dm(text="hi", update_id=1, sender=ALEX):
    return InboundMessage(
        update_id=update_id,
        chat_id=7,
        chat_type="private",
        chat_title="Alex",
        message_id=100 + update_id,
        sent_at=1000 + update_id,
        text=text,
        model_text=text,
        sender=sender,
    )


async def _messages(chat_id=7):
    return list(reversed(await get_message_repository().page(chat_id, limit=100)))


async def _seed_chat(manager):
    await manager.handle_inbound(_dm("hello", 1))


async def test_paused_chat_records_message_without_reply(seeded, fake_model, fake_bot):
    manager = get_conversation_manager()
    await _seed_chat(manager)
    await manager.set_mode(7, "paused")

    assert await manager.handle_inbound(_dm("are you there?", 2)) is None

    last = (await _messages())[-1]
    assert (last.status, last.ignore_reason) == ("ignored", "paused")
    assert len(fake_bot.sent) == 1


async def test_timed_pause_expires_and_bot_answers_again(seeded, fake_model, fake_bot):
    manager = get_conversation_manager()
    await _seed_chat(manager)
    await manager.set_mode(7, "paused", paused_until=now_ms() - 1)

    reply = await manager.handle_inbound(_dm("back?", 2))

    assert reply is not None and (await get_chat_repository().get(7)).mode == "active"


async def test_manual_mode_raises_needs_attention(seeded, fake_model, fake_bot):
    manager = get_conversation_manager()
    await _seed_chat(manager)
    await manager.set_mode(7, "manual")
    listener = hub.subscribe(frozenset({"system"}))

    await manager.handle_inbound(_dm("help please", 2))

    names = [listener.queue.get_nowait().event for _ in range(listener.queue.qsize())]
    assert "chat.needs_attention" in names and len(fake_bot.sent) == 1


async def test_operator_message_is_in_next_turn_history(seeded, fake_model, fake_bot):
    manager = get_conversation_manager()
    await _seed_chat(manager)
    await manager.set_mode(7, "manual")
    await manager.handle_inbound(_dm("what is the plan?", 2))
    await manager.send_as_bot(7, "We meet at noon.")
    await manager.set_mode(7, "active")

    await manager.handle_inbound(_dm("when again?", 3))

    seen = fake_model.user_texts()
    assert seen[-3:] == ["what is the plan?", "We meet at noon.", "when again?"]
    assert fake_bot.sent[-2]["text"] == "We meet at noon."


async def test_kill_switch_stops_replies_everywhere(seeded, fake_model, fake_bot):
    manager = get_conversation_manager()
    await manager.set_bot_paused(True)
    assert await manager.handle_inbound(_dm()) is None
    await manager.set_bot_paused(False)
    assert await manager.handle_inbound(_dm("again", 2)) is not None
    assert (await _messages())[0].ignore_reason == "bot_paused"


async def test_blocked_user_is_never_answered(seeded, fake_model, fake_bot):
    manager = get_conversation_manager()
    await _seed_chat(manager)
    await get_user_repository().set_access(7, "blocked")
    assert await manager.handle_inbound(_dm("hi again", 2)) is None
    assert (await _messages())[-1].ignore_reason == "blocked_user"


async def test_stop_now_cancels_streaming_turn_and_sends_nothing(seeded, fake_model, fake_bot):
    fake_model.delay = 5
    manager = get_conversation_manager()
    task = asyncio.create_task(manager.handle_inbound(_dm()))
    while not fake_model.calls:
        await asyncio.sleep(0.01)

    result = await manager.stop_now(7)

    assert await task is None
    assert result["cancelled_turns"] == [1] and result["chat"].mode == "paused"
    assert fake_bot.sent == [] and (await get_turn_repository().get(1)).status == "cancelled"


async def test_admin_command_pauses_chat(seeded, fake_model, fake_bot, monkeypatch):
    monkeypatch.setenv("TLLMX_ADMIN_TELEGRAM_IDS", "7")
    get_settings.cache_clear()
    manager = get_conversation_manager()
    await _seed_chat(manager)
    await manager.handle_inbound(_dm("/hyena_pause 2h", 2))
    chat = await get_chat_repository().get(7)
    assert chat.mode == "paused" and chat.paused_until > now_ms()
    assert "Paused" in fake_bot.sent[-1]["text"]


async def test_leave_requires_matching_confirmation(seeded, fake_model, fake_bot):
    manager = get_conversation_manager()
    await get_chat_repository().upsert(chat_id=GROUP, type="group", title="Pack", seen_at=1)
    with pytest.raises(ConfirmationMismatch):
        await manager.leave(GROUP, confirm="wrong")
    chat = await manager.leave(GROUP, confirm="Pack", goodbye="Bye!")
    assert chat.mode == "stopped" and fake_bot.left == [GROUP]


async def test_draft_is_not_sent_and_not_in_history(seeded, fake_model, fake_bot):
    manager = get_conversation_manager()
    await _seed_chat(manager)
    fake_model.reply = "a draft"
    draft = await manager.draft_reply(7)
    assert draft.output_text == "a draft" and draft.history_json is None
    assert len(fake_bot.sent) == 1
    history = await get_turn_repository().recent_succeeded(7, context_epoch=0, limit=10)
    assert draft.id not in [t.id for t in history]


async def test_scheduled_message_sends_once_when_due(seeded, fake_model, fake_bot):
    manager = get_conversation_manager()
    await _seed_chat(manager)
    await manager.schedule(7, "Reminder!", now_ms() - 1)
    assert await manager.run_due_schedules() == 1
    assert await manager.run_due_schedules() == 0
    assert fake_bot.sent[-1]["text"] == "Reminder!"


async def test_edit_and_delete_bot_message(seeded, fake_model, fake_bot):
    manager = get_conversation_manager()
    reply = await manager.handle_inbound(_dm())
    edited = await manager.edit_bot_message(reply.id, "hello there")
    deleted = await manager.delete_bot_message(reply.id)
    assert edited.text == "hello there" and edited.edited_at
    assert deleted.deleted_at and fake_bot.deleted == [(7, reply.tg_message_id)]
    inbound = (await _messages())[0]
    with pytest.raises(MessageNotEditable):
        await manager.edit_bot_message(inbound.id, "nope")


async def test_group_reply_to_bot_without_mention_is_ignored(seeded, fake_model, fake_bot):
    reply_only = InboundMessage(
        update_id=50,
        chat_id=GROUP,
        chat_type="supergroup",
        chat_title="Pack",
        message_id=50,
        sent_at=50,
        text="and then?",
        model_text="Alex: and then?",
        sender=ALEX,
        replies_to_bot=True,
    )
    assert await get_conversation_manager().handle_inbound(reply_only) is None
    stored = (await _messages(GROUP))[0]
    assert (stored.status, stored.ignore_reason) == ("ignored", "not_mentioned")
    assert fake_bot.sent == []


async def test_group_shows_up_when_the_bot_is_added_and_is_marked_when_removed(seeded, fake_bot):
    manager = get_conversation_manager()
    event = ChatMembership(
        update_id=1,
        chat_id=GROUP,
        chat_type="supergroup",
        chat_title="Pack",
        status="member",
        is_member=True,
        changed_by=ALEX,
        at=5000,
    )
    joined = await manager.handle_membership(event)
    assert (joined.title, joined.type, joined.left_at) == ("Pack", "supergroup", None)

    removed = await manager.handle_membership(
        event.model_copy(update={"status": "kicked", "is_member": False})
    )
    assert removed.left_at == 5000
    await get_chat_repository().update(GROUP, mode="stopped")
    rejoined = await manager.handle_membership(event)
    assert (rejoined.left_at, rejoined.mode) == (None, "active")
    actions = [row["action"] for row in await get_audit_repository().list()]
    assert actions[:3] == ["chat.joined", "chat.removed", "chat.joined"]
