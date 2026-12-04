"""Chat browsing, annotation, export, search, inspection and deletion."""

import pytest

from app.messaging.chat_service import get_chat_manager
from app.messaging.chat_service.errors import ConfirmationMismatch
from app.messaging.chat_service.service import ChatFilter
from app.messaging.conversation_service import get_conversation_manager
from app.messaging.telegram_service.models import InboundMessage, Sender


def _dm(text, update_id):
    return InboundMessage(
        update_id=update_id,
        chat_id=7,
        chat_type="private",
        chat_title="Alex",
        message_id=100 + update_id,
        sent_at=1000 + update_id,
        text=text,
        model_text=text,
        sender=Sender(id=7, first_name="Alex"),
    )


@pytest.fixture
async def talked(seeded, fake_model, fake_bot):
    manager = get_conversation_manager()
    await manager.handle_inbound(_dm("the blue whale is large", 1))
    await manager.handle_inbound(_dm("tell me about penguins", 2))
    return seeded


async def test_detail_has_stats_and_participants(talked):
    detail = await get_chat_manager().chat_detail(7)
    assert detail["stats"]["inbound"] == 2 and detail["stats"]["answered"] == 2
    assert detail["participants"][0]["id"] == 7


async def test_unread_counts_inbound_until_read(talked):
    chats = get_chat_manager()
    assert (await chats.get_chat(7)).unread_count == 2
    assert (await chats.mark_read(7)).unread_count == 0


async def test_filters_tags_and_archive(talked):
    chats = get_chat_manager()
    tag = await chats.add_tag("vip", "#ff0000")
    await chats.set_tags(7, [tag])
    assert [c["id"] for c in await chats.list_chats(ChatFilter(tag_id=tag))] == [7]
    await chats.set_chat_fields(7, {"archived": True})
    assert await chats.list_chats(ChatFilter()) == []
    assert len(await chats.list_chats(ChatFilter(archived=True))) == 1


async def test_search_finds_words_and_marks_hits(talked):
    rows = await get_chat_manager().search("whale")
    assert len(rows) == 1 and "[[whale]]" in rows[0]["snippet"]
    assert await get_chat_manager().search('" OR 1=1 --') == []


@pytest.mark.parametrize("fmt", ["json", "md", "csv"])
async def test_export_contains_every_message(talked, fmt):
    content, media_type, name = await get_chat_manager().export_chat(7, fmt)
    assert "penguins" in content and name == f"chat-7.{fmt}" and media_type


async def test_inspector_shows_instructions_and_model_messages(talked):
    detail = await get_chat_manager().turn_detail(1)
    assert "spotted hyena" in detail["turn"]["instructions_text"]
    assert [m["role"] for m in detail["new_messages"]] == ["user", "assistant"]


async def test_delete_history_needs_confirmation_and_clears_search(talked):
    chats = get_chat_manager()
    with pytest.raises(ConfirmationMismatch):
        await chats.delete_history(7, "nope")
    assert await chats.delete_history(7, "Alex") == 4
    assert await chats.search("whale") == []
    assert (await chats.chat_detail(7))["stats"]["inbound"] == 0
