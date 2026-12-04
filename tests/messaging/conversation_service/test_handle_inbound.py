import asyncio

import pytest
from pydantic_ai.exceptions import ModelRateLimitError, ModelServerError
from telegram.error import Forbidden

from app.foundation.database_service import (
    get_chat_repository,
    get_message_repository,
    get_turn_repository,
    get_user_repository,
)
from app.foundation.events_service.functions import hub
from app.messaging.conversation_service import get_conversation_manager
from app.messaging.conversation_service.errors import ChatNotFound
from app.messaging.conversation_service.functions import typing as conversation_typing
from app.messaging.telegram_service.models import InboundMessage, Sender

ALEX = Sender(id=7, username="alex", first_name="Alex")


def _inbound(text="hi", *, update_id=1, chat_id=7, chat_type="private", mention=False):
    prefix = "" if chat_type == "private" else "Alex: "
    return InboundMessage(
        update_id=update_id,
        chat_id=chat_id,
        chat_type=chat_type,
        chat_title="Alex",
        message_id=100 + update_id,
        sent_at=1000 + update_id,
        text=text,
        model_text=prefix + text,
        sender=ALEX,
        mentions_bot=mention,
    )


async def _history(chat_id):
    return list(reversed(await get_message_repository().page(chat_id, limit=50)))


async def test_dm_message_creates_chat_user_message_turn_and_reply(seeded, fake_model, fake_bot):
    reply = await get_conversation_manager().handle_inbound(_inbound())

    messages = await _history(7)
    turn = await get_turn_repository().get(reply.turn_id)
    assert [(m.direction, m.status) for m in messages] == [("in", "answered"), ("out", "sent")]
    assert reply.text == "hello" and turn.status == "succeeded" and turn.prompt_tokens
    assert [{k: m[k] for k in ("chat_id", "text", "reply_to")} for m in fake_bot.sent] == [
        {"chat_id": 7, "text": "hello", "reply_to": 101}
    ]
    assert (await get_user_repository().get(7)).bio == "hiker"


async def test_duplicate_update_is_handled_once(seeded, fake_model, fake_bot):
    manager = get_conversation_manager()
    await manager.handle_inbound(_inbound())
    assert await manager.handle_inbound(_inbound()) is None
    assert len(fake_bot.sent) == 1


async def test_group_message_without_mention_is_stored_as_ignored(seeded, fake_model, fake_bot):
    result = await get_conversation_manager().handle_inbound(
        _inbound(chat_id=-100, chat_type="supergroup")
    )
    stored = (await _history(-100))[0]
    assert result is None and fake_bot.sent == []
    assert (stored.status, stored.ignore_reason) == ("ignored", "not_mentioned")


async def test_group_mention_is_answered_with_sender_prefix(seeded, fake_model, fake_bot):
    await get_conversation_manager().handle_inbound(
        _inbound("@yeena_bot hi", chat_id=-100, chat_type="group", mention=True)
    )
    assert fake_model.user_texts(0)[-1] == "Alex: @yeena_bot hi"


async def test_next_turn_sees_previous_turn_from_database(seeded, fake_model, fake_bot):
    manager = get_conversation_manager()
    await manager.handle_inbound(_inbound("my cat is Tom", update_id=1))
    await manager.handle_inbound(_inbound("name?", update_id=2))
    assert fake_model.user_texts(1) == ["my cat is Tom", "hello", "name?"]


async def test_clear_context_gives_next_turn_empty_history(seeded, fake_model, fake_bot):
    manager = get_conversation_manager()
    await manager.handle_inbound(_inbound("my cat is Tom", update_id=1))
    await manager.clear_context(7)
    await manager.handle_inbound(_inbound("name?", update_id=2))
    assert fake_model.user_texts(1) == ["name?"]


async def test_model_failure_marks_turn_and_message_failed(seeded, fake_model, fake_bot):
    fake_model.fail_with = ModelServerError(model_name="m", message="500 boom")
    reply = await get_conversation_manager().handle_inbound(_inbound())
    stored = (await _history(7))[0]
    assert reply is None and stored.status == "failed" and fake_bot.sent == []
    assert (await get_turn_repository().get(stored.turn_id)).error_type == "LlmUnavailableError"


async def test_blocked_send_is_stored_as_send_failed(seeded, fake_model, fake_bot):
    fake_bot.fail_send = Forbidden("bot was blocked by the user")
    reply = await get_conversation_manager().handle_inbound(_inbound())
    assert reply.status == "send_failed" and reply.tg_message_id is None


async def test_inbound_and_reply_are_published_as_events(seeded, fake_model, fake_bot):
    listener = hub.subscribe(frozenset({"chat:7"}))
    await get_conversation_manager().handle_inbound(_inbound())
    names = []
    while not listener.queue.empty():
        names.append(listener.queue.get_nowait().event)
    assert names[0] == "message.created" and "turn.completed" in names
    assert names[-1] == "message.created"


async def test_concurrent_chats_are_all_answered(seeded, fake_model, fake_bot):
    fake_model.delay = 0.02
    manager = get_conversation_manager()
    inbound = [_inbound(update_id=n, chat_id=n) for n in range(1, 4)]
    await asyncio.gather(*(manager.handle_inbound(i) for i in inbound))
    assert len(fake_bot.sent) == 3 and fake_model.max_active <= 2


async def test_clear_context_of_unknown_chat_raises_chat_not_found(seeded):
    with pytest.raises(ChatNotFound):
        await get_conversation_manager().clear_context(12345)


async def test_reasoning_is_stored_on_turn_and_never_sent(seeded, fake_model, fake_bot):
    fake_model.reasoning = "They said hi; greet back."
    reply = await get_conversation_manager().handle_inbound(_inbound())
    turn = await get_turn_repository().get(reply.turn_id)
    assert turn.reasoning_text == "They said hi; greet back." and turn.provider == "nvidia"
    assert fake_bot.sent[0]["text"] == "hello"


async def test_rate_limited_turn_sends_busy_reply(seeded, fake_model, fake_bot):
    fake_model.fail_with = ModelRateLimitError(model_name="m", message="429")
    reply = await get_conversation_manager().handle_inbound(_inbound())
    turn = await get_turn_repository().get(reply.turn_id)
    assert reply.origin == "system" and "try again" in fake_bot.sent[0]["text"]
    assert turn.status == "failed" and turn.error_type == "LlmRateLimitedError"


async def _first_running_turn(fake_model):
    while not fake_model.calls:
        await asyncio.sleep(0.01)
    return 1  # the first turn of a fresh database


async def test_cancel_stops_streaming_turn_and_sends_nothing(seeded, fake_model, fake_bot):
    fake_model.delay = 5
    manager = get_conversation_manager()
    task = asyncio.create_task(manager.handle_inbound(_inbound()))
    turn_id = await _first_running_turn(fake_model)

    assert await manager.cancel_turn(turn_id) is True
    assert await task is None

    turn = await get_turn_repository().get(turn_id)
    trigger = (await _history(7))[0]
    assert turn.status == "cancelled" and fake_bot.sent == []
    assert (trigger.status, trigger.ignore_reason) == ("ignored", "cancelled")


async def test_typing_indicator_repeats_while_generating(seeded, fake_model, fake_bot, monkeypatch):
    monkeypatch.setattr(conversation_typing, "INTERVAL_SECONDS", 0.01)
    fake_model.delay = 0.1
    await get_conversation_manager().handle_inbound(_inbound())
    assert len(fake_bot.actions) >= 2


async def test_unfinished_turns_are_failed_on_recover(seeded):
    turns = get_turn_repository()
    await get_chat_repository().upsert(chat_id=7, type="private", seen_at=1)
    stuck = await turns.create(
        chat_id=7, trigger_message_id=None, context_epoch=0, queued_at=1, settings_json="{}"
    )

    assert await get_conversation_manager().recover() == 1
    assert (await turns.get(stuck.id)).error_type == "Interrupted"
