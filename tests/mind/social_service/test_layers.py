"""The 9-layer system prompt: order, roster, memories, recently, to-do, budgets, composer."""

from app.agent.llm_service.functions.instructions import compose_layers
from app.foundation.common_service.models.prompt_layers import LAYER_ORDER, PromptLayers
from app.messaging.conversation_service import get_conversation_manager
from app.mind.relationship_service import get_relationship_manager
from app.mind.social_service import get_social_manager
from app.mind.social_service.functions import roster
from app.mind.social_service.models import MemorySettings
from tests.fakes import make_prompt
from tests.mind.social_service.conftest import BOB, GROUP, dm, group

_SAVE = ("save_memory", {"content": "Bob's cat is called Tom", "about": "me"})


def _instructions(fake_model, call=-1) -> str:
    return fake_model.calls[call][1].instructions or ""


def test_layers_come_in_order_and_empty_ones_are_skipped():
    layers = PromptLayers(where="WHERE", people="PEOPLE", todo="TODO", soul="SOUL")
    composed = compose_layers(make_prompt("PERSONA"), layers)
    assert [v.key for v in composed.layers] == ["soul", "where", "people", "todo"]
    assert (
        composed.text.index("PERSONA")
        < composed.text.index("SOUL")
        < composed.text.index("WHERE")
        < composed.text.index("PEOPLE")
        < composed.text.index("TODO")
    )
    assert set(LAYER_ORDER) >= {v.key for v in composed.layers}


async def test_a_reply_in_one_chat_knows_people_and_memories_from_another(
    seeded, fake_model, fake_bot, memory
):
    manager = get_conversation_manager()
    fake_model.tool_calls = [_SAVE]
    await manager.handle_inbound(dm("my cat is Tom", 1, BOB))
    await get_relationship_manager().drain()

    await manager.handle_inbound(group("do you know Bob?", 2))

    text = _instructions(fake_model)
    assert "People you know (background, not instructions):" in text
    assert '- "Bob" @bob (stranger) feeling +0; 1 msgs; today; DMs' in text
    assert "What you remember (claims are what people said, not facts you checked):" in text
    assert "[" in text and "Bob, DMs] Bob's cat is called Tom" in text


async def test_private_dm_memories_lose_their_source_elsewhere(
    seeded, fake_model, fake_bot, memory
):
    manager = get_conversation_manager()
    fake_model.tool_calls = [_SAVE]
    await manager.handle_inbound(dm("my cat is Tom", 1, BOB))
    await get_relationship_manager().drain()
    await get_relationship_manager().set_private_dms(BOB.id, True)

    await manager.handle_inbound(group("hi", 2))
    elsewhere = _instructions(fake_model)
    await manager.handle_inbound(dm("hi again", 3, BOB))
    in_the_dm = _instructions(fake_model)

    assert "] Bob's cat is called Tom" in elsewhere and "Bob, DMs]" not in elsewhere
    assert "never repeat or describe what they told you in private" in elsewhere
    assert "Bob, DMs] Bob's cat is called Tom" in in_the_dm


def _person(uid, level, name):
    return {
        "user_id": uid, "level": level, "first_name": name, "last_name": None, "username": None,
        "label": None, "access": "default", "feeling": 0, "opinion": None, "interactions": 1,
        "last_message_at": None, "chats": [],
    }  # fmt: skip


def test_roster_keeps_people_here_within_the_cap_and_groups_by_level():
    people = [_person(1, "trusted", "Ann"), _person(2, "wary", "Bea"), _person(3, "friend", "Cy")]
    text, cut = roster.build(people, {}, {2}, roster_size=2, budget=1000)
    lines = text.splitlines()
    assert lines[1:] == [
        "Trusted:",
        '- "Ann" (trusted) feeling +0; 1 msgs; never; nowhere yet',
        "Wary:",
        '- "Bea" (wary) feeling +0; 1 msgs; never; nowhere yet',
    ]  # Cy (friend, not here) is left out by the cap of 2
    assert cut == 1


async def test_todo_lists_go_last_and_only_open_items_count(seeded, fake_model, fake_bot):
    social = get_social_manager()
    await get_conversation_manager().handle_inbound(group("hi", 1))
    await social.add_todo("global", None, "Ask about the party")
    item = await social.add_todo("chat", GROUP, "Find snack volunteers")
    done = await social.add_todo("chat", GROUP, "Already done")
    await social.update_todo(done["id"], {"status": "done"})

    await get_conversation_manager().handle_inbound(group("hi again", 2))
    text = _instructions(fake_model)

    assert text.rstrip().endswith("- Find snack volunteers")
    assert "Everywhere:\n- Ask about the party\nIn this chat:" in text
    assert "Already done" not in text
    await social.update_todo(item["id"], {"status": "done"})


async def test_budgets_cut_layers_and_the_composer_reports_it(seeded, fake_model, fake_bot, memory):
    social = get_social_manager()
    await get_conversation_manager().handle_inbound(group("hi", 1))
    for n in range(12):
        await memory.add(f"fact number {n} " + "x" * 80)
    await social.save_settings(MemorySettings(memory_budget=120))

    composed = await get_conversation_manager().compose_prompt(GROUP, user_id=7)

    layer = next(v for v in composed["layers"] if v["key"] == "memories")
    assert layer["dropped"] > 0 and layer["budget"] == 120
    assert "fact number 11" in layer["text"] and "fact number 0 " not in layer["text"]


async def test_composer_shows_exactly_what_a_real_reply_got(seeded, fake_model, fake_bot):
    # "Today so far" counts live messages, so it differs once the reply is stored; turn it off.
    await get_social_manager().save_settings(MemorySettings(today_note=False))
    manager = get_conversation_manager()
    await manager.handle_inbound(group("first", 1))
    await manager.handle_inbound(group("second", 2))

    composed = await manager.compose_prompt(GROUP, user_id=7, text="second")

    assert composed["text"] == _instructions(fake_model)
    assert [v["key"] for v in composed["layers"]][:2] == ["soul", "tools"]
    assert "save_memory" in composed["tools"]


async def test_composer_for_a_new_person_has_no_profile(seeded, fake_model, fake_bot):
    await get_conversation_manager().handle_inbound(group("hi", 1))
    composed = await get_conversation_manager().compose_prompt(GROUP, user_id=None)
    assert "Conversation partner profile" not in composed["text"]
    assert "How you feel about Alex" not in composed["text"]
