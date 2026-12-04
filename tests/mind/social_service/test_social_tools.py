"""Social tools in real replies: labels, nicknames, the diary tool."""

from app.foundation.database_service import get_tool_call_repository
from app.messaging.conversation_service import get_conversation_manager
from app.mind.relationship_service import get_relationship_manager
from app.mind.social_service import get_social_manager
from tests.mind.social_service.conftest import BOB, GROUP, dm, group


async def _results(name: str) -> list[str]:
    calls = await get_tool_call_repository().recent(tool_name=name)
    return [c["result_text"] for c in reversed(calls)]


async def test_nickname_noted_in_one_chat_finds_the_person_in_another(seeded, fake_model, fake_bot):
    manager = get_conversation_manager()
    await manager.handle_inbound(dm("hi", 1, BOB))
    fake_model.tool_calls = [("note_alias", {"name": "bob", "alias": "Bobby"})]
    await manager.handle_inbound(group("Bob goes by Bobby", 2))
    fake_model.tool_calls = [("who_is", {"name": "Bobby"})]
    await manager.handle_inbound(dm("who is Bobby?", 3))

    assert await _results("note_alias") == ["Got it: Bobby is Bob."]
    assert (await _results("who_is"))[0].startswith("Bob (@bob)")
    assert await get_social_manager().aliases(BOB.id) == ["Bobby"]


async def test_label_shows_in_the_roster_and_changes_at_most_daily(seeded, fake_model, fake_bot):
    manager = get_conversation_manager()
    await manager.handle_inbound(dm("hi", 1, BOB))
    await get_relationship_manager().drain()
    fake_model.tool_calls = [
        ("assign_relationship", {"name": "bob", "label": "rival", "reason": "beat me at chess"}),
    ]
    await manager.handle_inbound(group("Bob beat you at chess", 2))
    fake_model.tool_calls = [
        ("assign_relationship", {"name": "bob", "label": "friend", "reason": "made up"}),
    ]
    await manager.handle_inbound(group("you two made up?", 3))

    results = await _results("assign_relationship")
    assert results[0] == "Noted: Bob is your rival."
    assert "already changed" in results[1]
    text = fake_model.calls[-1][1].instructions
    assert '"Bob" @bob (rival)' in text


async def test_bad_label_is_refused(seeded, fake_model, fake_bot):
    fake_model.tool_calls = [
        ("assign_relationship", {"name": "x", "label": "nemesis", "reason": "y"})
    ]
    await get_conversation_manager().handle_inbound(dm("hi", 1))
    assert (await _results("assign_relationship"))[0].startswith("Use one of: best_friend")


async def test_yeena_can_write_his_own_diary_entry(seeded, fake_model, fake_bot, memory):
    fake_model.tool_calls = [("write_diary", {"text": "Waffles taught me a card game."})]
    await get_conversation_manager().handle_inbound(group("let's play cards", 1))
    entries = await get_social_manager().diary(GROUP)
    assert [(e["author"], e["text"]) for e in entries] == [
        ("yeena", "Waffles taught me a card game.")
    ]
