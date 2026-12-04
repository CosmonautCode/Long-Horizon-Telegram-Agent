"""Keeping up with today: the "Today so far" note, daytime diary entries, auto-saved memories."""

from app.agent.llm_service import get_llm_manager
from app.foundation.common_service.clock import now_ms
from app.messaging.conversation_service import get_conversation_manager
from app.mind.social_service import get_social_manager
from app.mind.social_service.functions import autosave, recently
from app.mind.social_service.models import MemorySettings
from tests.mind.social_service.conftest import BOB, GROUP, dm, group


def _instructions(fake_model) -> str:
    return fake_model.calls[-1][1].instructions or ""


async def _settings(**changes) -> None:
    await get_social_manager().save_settings(MemorySettings(**changes))


async def test_today_so_far_lists_every_active_chat_without_content(seeded, fake_model, fake_bot):
    manager = get_conversation_manager()
    await manager.handle_inbound(group("secret plans for tonight", 1))
    await manager.handle_inbound(dm("hi", 2, BOB))

    text = _instructions(fake_model)
    assert "Today so far:" in text
    assert "- Hyena Den: 1 messages from Alex; you replied 1 times;" in text
    assert "- DM with Bob (this chat): 1 messages from Bob;" in text
    assert "secret plans" not in text.split("Today so far:")[1].split("\n\n")[0]


def test_today_lines_shorten_long_name_lists():
    row = {"chat_id": 1, "title": "Den", "type": "group", "incoming": 9, "replies": 2,
           "last_at": 0, "people": "A,B,C,D,E,F"}  # fmt: skip
    [line] = recently.today_lines([row], chat_id=5, now=3 * 3_600_000)
    assert (
        line == "- Den: 9 messages from A, B, C, D and 2 others; you replied 2 times; last 3 h ago"
    )


async def test_busy_chats_get_daytime_entries_and_the_night_only_adds_the_rest(
    seeded, fake_model, fake_bot, memory
):
    await _settings(diary_every_messages=10)
    manager, social = get_conversation_manager(), get_social_manager()
    start = now_ms() - 60_000
    for n in range(6):  # 6 messages in, 6 replies out
        await manager.handle_inbound(group(f"message {n}", n + 1, sent_at=start + n))
    fake_model.reply = "The pack talked a lot this morning."

    assert await social.run_daytime(get_llm_manager()) == 1
    assert await social.run_daytime(get_llm_manager()) == 0  # nothing new since
    [entry] = await social.diary(GROUP)
    assert (entry["author"], entry["text"]) == ("daytime", "The pack talked a lot this morning.")

    fake_model.reply = "hello"
    await manager.handle_inbound(dm("what have you been up to?", 20, BOB))
    assert "Hyena Den" in _instructions(fake_model)
    assert "The pack talked a lot this morning." in _instructions(fake_model)


async def test_quiet_conversations_are_read_for_lasting_facts_once(
    seeded, fake_model, fake_bot, memory
):
    await _settings(memory_quiet_minutes=5, memory_min_messages=2)
    manager, social = get_conversation_manager(), get_social_manager()
    earlier = now_ms() - 30 * 60_000
    await manager.handle_inbound(
        dm("my cat is called Tom", 1, BOB).model_copy(update={"sent_at": earlier})
    )
    await manager.handle_inbound(
        dm("I start at the bakery in January", 2, BOB).model_copy(update={"sent_at": earlier + 1})
    )
    fake_model.reply = (
        'Here: [{"about": "Bob", "fact": "Bob has a cat called Tom"},'
        ' {"about": "Bob", "fact": "Bob starts a job at a bakery in January"},'
        ' {"about": "Bob", "fact": "Bob owns a cat named Tom"}]'
    )

    assert await social.run_autosave(get_llm_manager()) == 2  # the second cat fact is a repeat
    assert await social.run_autosave(get_llm_manager()) == 0  # already read
    saved = [m for m in memory.list_all() if m.source == "auto"]
    assert {m.content for m in saved} == {"Bob has a cat called Tom",
                                          "Bob starts a job at a bakery in January"}  # fmt: skip
    assert all(m.about_user_id == BOB.id and m.chat_id == BOB.id for m in saved)


async def test_a_chat_still_talking_is_not_read_yet(seeded, fake_model, fake_bot, memory):
    await _settings(memory_quiet_minutes=15, memory_min_messages=2)
    await get_conversation_manager().handle_inbound(dm("my cat is called Tom", 1, BOB))
    await get_conversation_manager().handle_inbound(dm("and a dog", 2, BOB))
    fake_model.reply = '[{"about": "Bob", "fact": "Bob has a cat called Tom"}]'
    assert await get_social_manager().run_autosave(get_llm_manager()) == 0


def test_facts_are_read_from_messy_answers():
    assert autosave.facts_from("nothing") == []
    assert autosave.facts_from('[{"about": "A", "fact": "A likes tea"}, {"oops": 1}]') == [
        {"about": "A", "fact": "A likes tea"}
    ]
