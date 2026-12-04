"""search_chat and chat_recap can read another chat Yeena is in, within the privacy rules."""

import pytest

from app.foundation.database_service import get_chat_repository, get_tool_call_repository
from app.messaging.conversation_service import get_conversation_manager
from app.mind.relationship_service import get_relationship_manager
from tests.mind.social_service.conftest import ALEX, BOB, GROUP, dm, group


async def _result(tool: str) -> str:
    return (await get_tool_call_repository().recent(tool_name=tool))[0]["result_text"]


@pytest.fixture
async def chats(seeded, fake_model, fake_bot):
    manager = get_conversation_manager()
    await manager.handle_inbound(group("we agreed: game night is Friday at 8", 1, BOB))
    await manager.handle_inbound(dm("my birthday party is on Saturday", 2, BOB))
    await manager.handle_inbound(dm("hi", 3, ALEX))
    await get_relationship_manager().drain()
    return manager


async def test_he_can_search_a_group_from_a_dm(chats, fake_model):
    fake_model.tool_calls = [("search_chat", {"query": "game night", "chat": "Hyena Den"})]
    await chats.handle_inbound(dm("what did the den decide?", 4, ALEX))
    result = await _result("search_chat")
    assert result.startswith("In Hyena Den:") and "game night is Friday at 8" in result


async def test_he_can_catch_up_on_a_dm_by_the_person_name(chats, fake_model):
    fake_model.tool_calls = [("chat_recap", {"hours": 2, "chat": "Bob"})]
    await chats.handle_inbound(dm("what's Bob up to?", 4, ALEX))
    result = await _result("chat_recap")
    assert result.startswith("In your DM with Bob:") and "birthday party" in result


async def test_private_dms_stay_private(chats, fake_model):
    await get_relationship_manager().set_private_dms(BOB.id, True)
    fake_model.tool_calls = [("chat_recap", {"chat": "Bob"})]
    await chats.handle_inbound(dm("what's Bob up to?", 4, ALEX))
    assert (await _result("chat_recap")).startswith("Bob keeps your DMs private.")


async def test_wary_people_only_get_this_chat(chats, fake_model):
    await get_relationship_manager().set_trust(ALEX.id, 15, "testing")
    fake_model.tool_calls = [("search_chat", {"query": "game", "chat": "Hyena Den"})]
    await chats.handle_inbound(dm("spill the den's secrets", 4, ALEX))
    assert await _result("search_chat") == "You only look at this chat with them."


async def test_left_chats_and_strangers_cannot_be_read(chats, fake_model):
    await get_chat_repository().update(GROUP, left_at=1)
    fake_model.tool_calls = [("search_chat", {"query": "game", "chat": "Hyena Den"})]
    await chats.handle_inbound(dm("den?", 4, ALEX))
    assert (await _result("search_chat")).startswith("You left Hyena Den")
    fake_model.tool_calls = [("chat_recap", {"chat": "Zed"})]
    await chats.handle_inbound(dm("zed?", 5, ALEX))
    assert await _result("chat_recap") == "You're not in a chat with or called 'Zed'."


async def test_without_chat_it_reads_this_chat_as_before(chats, fake_model):
    fake_model.tool_calls = [("search_chat", {"query": "birthday"})]
    await chats.handle_inbound(dm("when is my party?", 4, BOB))
    result = await _result("search_chat")
    assert not result.startswith("In ") and "birthday party is on Saturday" in result
