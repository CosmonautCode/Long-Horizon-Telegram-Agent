import pytest

from app.foundation.database_service import (
    get_chat_repository,
    get_message_repository,
    get_settings_repository,
    get_turn_repository,
    get_user_repository,
)
from app.foundation.database_service.errors import RecordNotFound
from app.foundation.database_service.models import UserProfile
from app.foundation.database_service.repositories.messages import NewMessage

GROUP_ID = -1001234567890


def _inbound(chat_id: int, update_id: int, sent_at: int, text: str = "hi") -> NewMessage:
    return NewMessage(
        chat_id=chat_id,
        direction="in",
        origin="user",
        text=text,
        status="received",
        sent_at=sent_at,
        recorded_at=sent_at,
        tg_update_id=update_id,
        tg_message_id=update_id,
    )


async def _succeed(turns, chat_id: int, epoch: int, at: int) -> int:
    turn = await turns.create(
        chat_id=chat_id,
        trigger_message_id=None,
        context_epoch=epoch,
        queued_at=at,
        settings_json="{}",
    )
    await turns.mark_succeeded(
        turn.id,
        output_text="ok",
        history_json="[]",
        prompt_tokens=1,
        completion_tokens=1,
        finished_at=at + 1,
    )
    return turn.id


async def test_negative_chat_id_round_trips(db):
    chats = get_chat_repository()
    await chats.upsert(chat_id=GROUP_ID, type="supergroup", title="Pack", seen_at=1)
    chat = await chats.get(GROUP_ID)
    assert chat is not None and chat.id == GROUP_ID and chat.title == "Pack"


async def test_inbound_message_updates_chat_activity_in_same_transaction(db):
    chats, messages = get_chat_repository(), get_message_repository()
    await chats.upsert(chat_id=5, type="private", seen_at=1)

    stored = await messages.insert(_inbound(5, update_id=10, sent_at=1000))

    chat = await chats.get(5)
    assert stored is not None and stored.context_epoch == 0
    assert chat.message_count == 1 and chat.last_message_at == 1000


async def test_duplicate_update_id_is_stored_once(db):
    chats, messages = get_chat_repository(), get_message_repository()
    await chats.upsert(chat_id=5, type="private", seen_at=1)

    first = await messages.insert(_inbound(5, update_id=10, sent_at=1000))
    second = await messages.insert(_inbound(5, update_id=10, sent_at=1000))

    assert first is not None and second is None
    assert (await chats.get(5)).message_count == 1


async def test_message_page_uses_before_id_cursor(db):
    chats, messages = get_chat_repository(), get_message_repository()
    await chats.upsert(chat_id=5, type="private", seen_at=1)
    ids = [(await messages.insert(_inbound(5, n, n))).id for n in range(1, 6)]

    first_page = await messages.page(5, limit=2)
    second_page = await messages.page(5, before_id=first_page[-1].id, limit=2)

    assert [m.id for m in first_page] == [ids[4], ids[3]]
    assert [m.id for m in second_page] == [ids[2], ids[1]]


async def test_recent_succeeded_turns_respect_context_epoch(db):
    chats, turns = get_chat_repository(), get_turn_repository()
    await chats.upsert(chat_id=5, type="private", seen_at=1)
    await _succeed(turns, 5, epoch=0, at=1)
    epoch = await chats.increment_context_epoch(5)
    new_id = await _succeed(turns, 5, epoch=epoch, at=3)

    recent = await turns.recent_succeeded(5, context_epoch=epoch, limit=10)

    assert [t.id for t in recent] == [new_id]


async def test_recent_succeeded_turns_are_oldest_first_and_limited(db):
    chats, turns = get_chat_repository(), get_turn_repository()
    await chats.upsert(chat_id=5, type="private", seen_at=1)
    ids = [await _succeed(turns, 5, epoch=0, at=n * 10) for n in range(4)]

    recent = await turns.recent_succeeded(5, context_epoch=0, limit=2)

    assert [t.id for t in recent] == ids[2:]


async def test_clearing_context_of_unknown_chat_raises_not_found(db):
    with pytest.raises(RecordNotFound):
        await get_chat_repository().increment_context_epoch(999)


async def test_user_upsert_keeps_first_seen_and_bio(db):
    users = get_user_repository()
    await users.upsert(UserProfile(id=7, first_name="Ann"), seen_at=10)
    await users.set_bio(7, "likes cats", fetched_at=11)

    user = await users.upsert(UserProfile(id=7, first_name="Anne"), seen_at=20)

    assert (user.first_name, user.bio, user.first_seen_at, user.last_seen_at) == (
        "Anne",
        "likes cats",
        10,
        20,
    )


async def test_settings_value_overwrites(db):
    settings = get_settings_repository()
    await settings.set("persona", "one")
    await settings.set("persona", "two")
    assert await settings.get("persona") == "two"
