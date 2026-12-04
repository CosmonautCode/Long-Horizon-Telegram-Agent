"""Tools used during real replies: chat tools stay in their chat, actions reach Telegram."""

from types import SimpleNamespace

from app.agent.tool_service import get_tool_manager
from app.foundation.common_service.clock import now_ms
from app.foundation.common_service.models.tools import ToolContext, ToolRun, ToolUpdate
from app.foundation.database_service import get_message_repository, get_tool_call_repository
from app.messaging.chat_service.functions import tools as chat_tools
from app.messaging.conversation_service import get_conversation_manager
from app.messaging.telegram_service.models import InboundMessage, Sender
from app.mind.relationship_service import get_relationship_manager

ALEX = Sender(id=7, username="alex", first_name="Alex")
BOB = Sender(id=8, username="bob", first_name="Bob")


def _group(text, n, sender=ALEX, chat_id=-100):
    return InboundMessage(
        update_id=n, chat_id=chat_id, chat_type="supergroup", chat_title="Pack",
        message_id=100 + n, sent_at=now_ms(), text=text,
        model_text=f"{sender.first_name}: {text}", sender=sender, mentions_bot=True,
    )  # fmt: skip


def _ctx(chat_id=-100, sender=7):
    context = ToolContext(chat_id=chat_id, chat_type="supergroup", sender_user_id=sender)
    return SimpleNamespace(deps=ToolRun(context=context))


async def _results(name):
    calls = await get_tool_call_repository().recent(tool_name=name)
    return [c["result_text"] for c in calls]


async def test_chat_history_tools_stay_in_this_chat_but_people_are_found_anywhere(
    seeded, fake_model, fake_bot
):
    manager = get_conversation_manager()
    await manager.handle_inbound(_group("@yeena_bot the pizza place on King St is great", 1))
    await manager.handle_inbound(_group("@yeena_bot secret pizza plans", 2, BOB, chat_id=-200))

    found = await chat_tools.search_chat(_ctx(), "pizza")
    assert "King St" in found and "secret" not in found
    recap = await chat_tools.chat_recap(_ctx(), 2)
    assert "Alex: @yeena_bot the pizza place" in recap and "you: hello" in recap
    assert (await chat_tools.who_is(_ctx(), "alex")).startswith("Alex (@alex)")
    assert (await chat_tools.who_is(_ctx(), "bob")).startswith("Bob (@bob)")  # any chat (P3)
    assert "You don't know anyone called 'zed'" in await chat_tools.who_is(_ctx(), "zed")
    assert await chat_tools.search_chat(SimpleNamespace(deps=None), "x") == (
        "This only works inside a chat."
    )


async def test_model_can_react_when_the_tool_is_switched_on(seeded, fake_model, fake_bot):
    await get_tool_manager().update("react", ToolUpdate(enabled=True))
    fake_model.tool_calls = [("react", {"emoji": "🔥"})]

    await get_conversation_manager().handle_inbound(_group("@yeena_bot I passed!", 1))

    assert fake_bot.reactions == [(-100, 101, "🔥")]
    assert await _results("react") == ["Reacted with 🔥."]


def _offered(fake_model) -> set[str]:
    return {tool.name for tool in fake_model.calls[-1][1].function_tools}


async def test_wary_people_get_only_the_tools_allowed_for_them(seeded, fake_model, fake_bot):
    manager = get_conversation_manager()
    await manager.handle_inbound(_group("@yeena_bot hi", 1))
    await get_relationship_manager().drain()
    await get_tool_manager().update("make_poll", ToolUpdate(enabled=True))
    stranger = _offered(fake_model)
    await get_relationship_manager().set_trust(7, 15, "was rude")  # wary

    await manager.handle_inbound(_group("@yeena_bot make a poll", 2))
    wary = _offered(fake_model)

    assert {"save_memory", "assign_relationship"} <= stranger
    assert {"search_memories", "who_is", "calculate", "weather"} <= wary
    assert not wary & {"make_poll", "save_memory", "delete_memory", "propose_soul_entry",
                       "write_diary", "assign_relationship", "note_alias"}  # fmt: skip
    await get_tool_manager().update("save_memory", ToolUpdate(wary=True))
    await manager.handle_inbound(_group("@yeena_bot remember this", 3))
    assert "save_memory" in _offered(fake_model)


async def test_dangerous_people_get_no_tools(seeded, fake_model, fake_bot):
    manager = get_conversation_manager()
    await manager.handle_inbound(_group("@yeena_bot hi", 1))
    relationships = get_relationship_manager()
    await relationships.drain()
    await relationships.set_trust(7, 3, "phishing")  # dangerous, blocked
    await relationships.unblock(7)  # answered again, but still dangerous

    await manager.handle_inbound(_group("@yeena_bot hello?", 2))

    assert _offered(fake_model) == set()
    assert "Tools you can use" not in fake_model.calls[-1][1].instructions
    composed = await manager.compose_prompt(-100, user_id=7)
    assert composed["tools"] == [] and composed["level"] == "dangerous"


async def test_trusted_person_gets_a_poll_and_it_shows_in_the_transcript(
    seeded, fake_model, fake_bot
):
    manager = get_conversation_manager()
    await manager.handle_inbound(_group("@yeena_bot hi", 1))
    await get_relationship_manager().drain()
    await get_relationship_manager().set_trust(7, 60, None)
    await get_tool_manager().update("make_poll", ToolUpdate(enabled=True))
    fake_model.tool_calls = [("make_poll", {"question": "Pizza?", "answers": ["yes", "no"]})]

    await manager.handle_inbound(_group("@yeena_bot make a poll", 2))

    assert fake_bot.polls == [{"chat_id": -100, "question": "Pizza?", "options": ["yes", "no"]}]
    texts = [m.text for m in await get_message_repository().page(-100, limit=10)]
    assert "Poll: Pizza?\n- yes\n- no" in texts


async def test_model_offered_tools_follow_the_defaults(seeded, fake_model, fake_bot):
    await get_conversation_manager().handle_inbound(_group("@yeena_bot hi", 1))
    _messages, info = fake_model.calls[-1]
    offered = {tool.name for tool in info.function_tools}
    assert {"save_memory", "search_chat", "relationship", "calculate", "weather"} <= offered
    assert not offered & {"react", "remind", "make_poll"}
