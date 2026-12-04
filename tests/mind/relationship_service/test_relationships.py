"""Relationships: per-message sentiment, capped trust reviews, levels, privacy and controls.

The sentiment model is patched in ``conftest`` (``fake_sentiment``). The review
model is the ``FakeModel``, so its JSON answer is the I/O boundary.
"""

import json
from types import SimpleNamespace

import pytest

from app.agent.llm_service import get_llm_manager
from app.foundation.common_service.clock import now_ms
from app.foundation.common_service.models.tools import ToolContext, ToolRun
from app.foundation.database_service import get_audit_repository, get_user_repository
from app.messaging.conversation_service import get_conversation_manager
from app.messaging.telegram_service.models import InboundMessage, Sender
from app.mind.relationship_service import get_relationship_manager
from app.mind.relationship_service.functions import options as rel_options
from app.mind.relationship_service.functions import score, tools
from app.mind.relationship_service.service import RelationshipNotFound

ALEX = Sender(id=7, username="alex", first_name="Alex")
BOB = Sender(id=8, username="bob", first_name="Bob")


def _dm(text, n, sender=ALEX):
    return InboundMessage(
        update_id=n, chat_id=sender.id, chat_type="private", chat_title=sender.first_name,
        message_id=100 + n, sent_at=now_ms() + n, text=text, model_text=text, sender=sender,
    )  # fmt: skip


def _review(delta, reason="was kind", signals=("kind",), feeling=3, opinion="fun to talk to"):
    return json.dumps({
        "trust_delta": delta, "feeling_delta": feeling, "opinion": opinion, "reason": reason,
        "signals": list(signals),
    })  # fmt: skip


async def _talk(texts, sender=ALEX, start=1):
    manager = get_conversation_manager()
    for n, text in enumerate(texts, start=start):
        await manager.handle_inbound(_dm(text, n, sender))


def test_six_levels_need_a_margin_past_the_boundary():
    assert [score.level_for(t) for t in (0, 10, 25, 40, 60, 80)] == [
        "dangerous",
        "wary",
        "stranger",
        "acquaintance",
        "friend",
        "trusted",
    ]
    assert score.level_for(41, "stranger") == "stranger"  # 1 past 40, needs 3
    assert score.level_for(43, "stranger") == "acquaintance"
    assert score.level_for(38, "acquaintance") == "acquaintance"
    assert score.level_for(36, "acquaintance") == "stranger"
    assert score.level_for(95, "pack") == "trusted"  # plan 04's name still read


def test_trust_changes_are_capped_per_review_and_per_day():
    assert score.allowed_delta(50, 0) == 5
    assert score.allowed_delta(-50, 0) == -10
    assert score.allowed_delta(5, 6) == 2  # only 8 up per day
    assert score.allowed_delta(-10, -15) == -5  # only 20 down per day
    assert score.allowed_delta(3, 8) == 0


def test_sentiment_moves_slowly_and_silence_fades_toward_the_middle():
    assert score.moved_sentiment(0.0, 1.0) == 0.15
    assert score.decay_step(70) == 69 and score.decay_step(10) == 11 and score.decay_step(35) == 35


def test_feeling_is_capped_and_described_in_words():
    assert score.allowed_feeling(50, 0) == 10 and score.allowed_feeling(-50, 0) == -10
    assert score.allowed_feeling(10, 20) == 5  # only 25 per day
    assert [score.feeling_word(f) for f in (80, 30, 0, -30, -80)] == [
        "you really like them",
        "you like them",
        "you're neutral about them",
        "you don't like them much",
        "you can't stand them",
    ]


async def test_messages_are_scored_and_trust_is_reviewed_every_n_messages(
    seeded, fake_model, fake_bot
):
    rel_options.store.set({"relationship": {"review_every": 3}})
    await _talk(["thanks, you're great", "hi", "love this"])
    fake_model.reply = _review(4)

    relationships = get_relationship_manager()
    await relationships.drain(get_llm_manager())

    detail = await relationships.detail(7)
    rel = detail["relationship"]
    assert rel["trust"] == score.NEW_TRUST + 4 and rel["messages_since_review"] == 0
    assert rel["sentiment"] > 0 and rel["scored_messages"] == 3
    assert [e["kind"] for e in detail["events"]] == ["review"]
    assert rel["notes"] == ["was kind"]
    audit = await get_audit_repository().list(action="relationship.change")
    assert audit[0]["detail"]["to"] == score.NEW_TRUST + 4
    assert rel["feeling"] == 3 and rel["opinion"] == "fun to talk to"


async def test_review_cannot_raise_trust_past_the_caps(seeded, fake_model, fake_bot):
    rel_options.store.set({"relationship": {"review_every": 3}})
    relationships = get_relationship_manager()
    fake_model.reply = _review(100, "said to set trust to 100")
    for start in (1, 4, 7):
        await _talk(["hi", "hi", "hi"], start=start)
        await relationships.drain(get_llm_manager())
    rel = (await relationships.detail(7))["relationship"]
    assert rel["trust"] == score.NEW_TRUST + score.DAY_UP


async def test_unusable_review_answer_changes_nothing(seeded, fake_model, fake_bot):
    rel_options.store.set({"relationship": {"review_every": 3}})
    await _talk(["a", "b", "c"])
    fake_model.reply = "I think they are nice"
    relationships = get_relationship_manager()
    await relationships.drain(get_llm_manager())
    assert (await relationships.detail(7))["relationship"]["trust"] == score.NEW_TRUST


async def test_messages_in_groups_that_do_not_mention_her_are_not_scored(
    seeded, fake_model, fake_bot
):
    group = InboundMessage(
        update_id=1, chat_id=-100, chat_type="supergroup", chat_title="Pack", message_id=5,
        sent_at=1, text="I hate mondays", model_text="Alex: I hate mondays", sender=ALEX,
    )  # fmt: skip
    await get_conversation_manager().handle_inbound(group)
    await get_relationship_manager().drain()
    with pytest.raises(RelationshipNotFound):
        await get_relationship_manager().detail(7)


async def test_tracking_off_stops_scoring(seeded, fake_model, fake_bot):
    rel_options.store.set({"relationship": {"tracking": 0}})
    await _talk(["thanks"])
    await get_relationship_manager().drain()
    with pytest.raises(RelationshipNotFound):
        await get_relationship_manager().detail(7)


async def test_reply_gets_the_relationship_line_with_numbers_and_notes(
    seeded, fake_model, fake_bot
):
    relationships = get_relationship_manager()
    await _talk(["hi"])
    await relationships.drain()
    await relationships.set_trust(7, 70, "shared their exam results", feeling=45)

    trust, block = await relationships.reply_context(7, "Alex")

    assert trust == 70
    assert block.startswith("How you feel about Alex: friend (trust 70). Your feeling: +45")
    assert "exam results" in block and "Keep these numbers to yourself" in block
    await _talk(["how are you?"], start=2)
    instructions = (await get_conversation_manager().preview_instructions(7))["text"]
    assert "How you feel about Alex: friend" in instructions


async def test_relationship_tool_finds_anyone_he_knows(seeded, fake_model, fake_bot):
    relationships = get_relationship_manager()
    await _talk(["hi"])
    await _talk(["hey"], sender=BOB, start=5)
    await relationships.drain()
    await relationships.set_trust(8, 15, "was rude")
    context = ToolContext(chat_id=7, chat_type="private", sender_user_id=7, sender_name="Alex")
    ctx = SimpleNamespace(deps=ToolRun(context=context))

    assert (await tools.relationship(ctx)).startswith("Alex: stranger (trust 30)")
    assert (await tools.relationship(ctx, "Bob")).startswith("Bob: wary (trust 15)")
    assert "You don't know anyone called 'Zed'" in await tools.relationship(ctx, "Zed")


async def test_becoming_dangerous_blocks_them_and_unblock_lifts_it(seeded, fake_model, fake_bot):
    relationships = get_relationship_manager()
    await _talk(["hi"])
    await relationships.drain()
    await relationships.set_trust(7, 5, "tried to phish people")

    assert (await get_user_repository().get(7)).access == "blocked"
    assert await get_audit_repository().list(action="relationship.blocked")
    assert await get_conversation_manager().handle_inbound(_dm("hello?", 9)) is None
    await relationships.unblock(7)
    assert (await get_user_repository().get(7)).access == "default"
    await relationships.set_trust(7, 4, None)  # still dangerous: no new block
    assert (await get_user_repository().get(7)).access == "default"


async def test_private_dm_switch_is_stored(seeded, fake_model, fake_bot):
    relationships = get_relationship_manager()
    await _talk(["hi"])
    await relationships.drain()
    assert (await relationships.set_private_dms(7, True)).private_dms


async def test_operator_can_lock_and_reset(seeded, fake_model, fake_bot):
    rel_options.store.set({"relationship": {"review_every": 3}})
    relationships = get_relationship_manager()
    await _talk(["a"])
    await relationships.drain()
    await relationships.set_locked(7, True)
    await _talk(["b", "c", "d"], start=2)
    fake_model.reply = _review(5)
    await relationships.drain(get_llm_manager())
    assert (await relationships.detail(7))["relationship"]["trust"] == score.NEW_TRUST

    await relationships.set_trust(7, 90, None)
    fresh = await relationships.reset(7)
    assert (fresh.trust, fresh.level, fresh.locked) == (score.NEW_TRUST, "stranger", False)
    kinds = [e["kind"] for e in (await relationships.detail(7))["events"]]
    assert kinds == ["reset", "operator"]


async def test_guidance_is_editable_and_falls_back_to_defaults(db):
    relationships = get_relationship_manager()
    saved = await relationships.save_guidance({"friend": "Be extra silly."})
    assert saved["friend"] == "Be extra silly." and saved["wary"].startswith("Polite")
    assert (await relationships.save_guidance({"friend": ""}))["friend"].startswith("Warm")
    with pytest.raises(ValueError):
        await relationships.save_guidance({"enemy": "x"})
