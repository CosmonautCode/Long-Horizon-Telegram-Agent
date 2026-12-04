"""Soul approval, the diary (nightly, manual, append-only, private DMs) and self-care."""

import sqlite3

import pytest

from app.agent.llm_service import get_llm_manager
from app.agent.llm_service.functions import limiter
from app.foundation.common_service.clock import now_ms
from app.foundation.database_service import get_diary_repository, get_tool_call_repository
from app.messaging.conversation_service import get_conversation_manager
from app.mind.relationship_service import get_relationship_manager
from app.mind.social_service import get_social_manager
from app.mind.social_service.functions import privacy
from tests.mind.social_service.conftest import BOB, GROUP, dm, group


def _instructions(fake_model) -> str:
    return fake_model.calls[-1][1].instructions or ""


async def test_soul_proposal_counts_only_after_approval(seeded, fake_model, fake_bot):
    manager, social = get_conversation_manager(), get_social_manager()
    fake_model.tool_calls = [("propose_soul_entry", {"text": "I never abandon my pack."})]
    await manager.handle_inbound(dm("what do you stand for?", 1))
    assert "never abandon my pack" not in _instructions(fake_model)

    pending = (await social.soul())["pending"]
    assert [e["text"] for e in pending] == ["I never abandon my pack."]
    await social.decide_soul(pending[0]["id"], "active")
    await manager.handle_inbound(dm("and now?", 2))
    assert "Things that are part of who you are:\n#1 I never abandon my pack." in (
        _instructions(fake_model)
    )


async def test_at_most_three_soul_proposals_wait(seeded, fake_model, fake_bot):
    fake_model.tool_calls = [("propose_soul_entry", {"text": f"belief {n}"}) for n in range(4)]
    manager = get_conversation_manager()
    for n in range(4):
        await manager.handle_inbound(dm(f"msg {n}", n + 1))
    assert len((await get_social_manager().soul())["pending"]) == 3


async def test_write_diary_now_summarises_today_and_feeds_recently(
    seeded, fake_model, fake_bot, memory
):
    manager = get_conversation_manager()
    await manager.handle_inbound(group("Moss is moving house next week", 1))
    fake_model.reply = "Moss told the pack he is moving next week."
    written = await get_social_manager().write_diary_now(None, get_llm_manager())
    assert written == 1

    fake_model.reply = "hello"
    await manager.handle_inbound(dm("hi", 2, BOB))
    text = _instructions(fake_model)
    assert "Recently (last 24 hours, every chat):" in text
    assert "Hyena Den" in text and "Moss told the pack he is moving next week." in text


async def test_nightly_diary_writes_yesterday_once_per_chat(seeded, fake_model, fake_bot, memory):
    yesterday = now_ms() - 86_400_000
    await get_conversation_manager().handle_inbound(group("hello pack", 1, sent_at=yesterday))
    social = get_social_manager()
    fake_model.reply = "A quiet day in the den."

    assert await social.run_nightly(get_llm_manager()) == 1
    assert await social.run_nightly(get_llm_manager()) == 0  # once per chat and day
    entries = await social.diary(GROUP)
    assert [(e["author"], e["text"]) for e in entries] == [("nightly", "A quiet day in the den.")]


async def test_busy_model_skips_the_diary_until_later(seeded, fake_model, fake_bot, memory):
    await get_conversation_manager().handle_inbound(group("hello pack", 1))
    limiter.configure(max_concurrency=2, rpm=30, first_pause=60)
    limiter.backoff()  # as if NVIDIA just answered 429
    assert await get_social_manager().write_diary_now(None, get_llm_manager()) == 0


async def test_diary_entries_are_append_only(seeded, fake_model, fake_bot, memory):
    await get_conversation_manager().handle_inbound(group("hi", 1))
    entry = await get_diary_repository().add(GROUP, "2026-12-01", "manual", "text", None)
    with sqlite3.connect(seeded) as conn, pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE diary_entries SET text = 'edited' WHERE id = ?", (entry,))


async def test_private_dm_diary_is_only_found_inside_that_dm(seeded, fake_model, fake_bot, memory):
    manager = get_conversation_manager()
    await manager.handle_inbound(dm("I adopted a cat", 1, BOB))
    await get_relationship_manager().drain()
    await get_relationship_manager().set_private_dms(BOB.id, True)
    fake_model.reply = "Bob adopted a cat."
    await get_social_manager().write_diary_now(BOB.id, get_llm_manager())

    fake_model.reply = "ok"
    fake_model.tool_calls = [("search_diary", {"query": "cat"})]
    await manager.handle_inbound(group("anything about cats?", 2))
    fake_model.tool_calls = [("search_diary", {"query": "cat"})]
    await manager.handle_inbound(dm("remember the cat?", 3, BOB))
    results = [c["result_text"] for c in reversed(await _tool_results("search_diary"))]
    assert results[0] == "Nothing in your diary about that."
    assert "Bob adopted a cat." in results[1]


async def _tool_results(name):
    return await get_tool_call_repository().recent(tool_name=name)


def test_copy_check_finds_six_words_in_a_row():
    source = "my sister is getting divorced and nobody knows yet"
    assert privacy.copied("Bob said his sister is getting divorced and nobody knows", [source])
    assert not privacy.copied("Bob has family news he keeps private", [source])


async def test_selfcare_summarises_and_archives_without_losing_anything(
    seeded, fake_model, fake_bot, memory
):
    for n in range(4):
        await memory.add(f"Waffles fact {n}")
    fake_model.reply = "Waffles facts 0 to 3, summarised."
    written = await get_social_manager().run_selfcare(get_llm_manager())

    assert written == 1
    live = [m.content for m in memory.live()]
    assert live == ["Waffles facts 0 to 3, summarised."]
    assert len(memory.list_all()) == 5  # originals kept, archived
