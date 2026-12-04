"""Plan 07: Yeena messages another person or group, through the Outbox by default."""

import pytest

from app.agent.tool_service import get_tool_manager
from app.foundation.common_service.models.tools import ToolUpdate
from app.foundation.database_service import (
    get_chat_people_repository,
    get_chat_repository,
    get_outbox_repository,
    get_tool_call_repository,
    get_user_repository,
)
from app.messaging.conversation_service import get_conversation_manager
from app.mind.relationship_service import get_relationship_manager
from tests.mind.social_service.conftest import ALEX, BOB, GROUP, dm, group


async def _result() -> str:
    calls = await get_tool_call_repository().recent(tool_name="message_chat")
    return calls[0]["result_text"]


def _to_bob(text="I'm running late", on_request=True):
    args = {"to": "Bob", "text": text, "why": "Alex asked", "on_request": on_request}
    return [("message_chat", args)]


@pytest.fixture
async def two_dms(seeded, fake_model, fake_bot):
    """Alex and Bob have both DM'd Yeena, so both DMs can be reached."""
    manager = get_conversation_manager()
    await manager.handle_inbound(dm("hi", 1, BOB))
    await manager.handle_inbound(dm("hi", 2, ALEX))
    fake_bot.sent.clear()
    return manager


async def test_a_request_waits_in_the_outbox_and_names_who_asked(two_dms, fake_model, fake_bot):
    fake_model.tool_calls = _to_bob()
    await two_dms.handle_inbound(dm("tell Bob I'm running late", 3))

    [item] = await two_dms.outbox(status="pending")
    assert item["target_chat_id"] == BOB.id and item["on_request"] == 1
    assert item["text"] == 'Alex asked me to pass this on: "I\'m running late"'
    assert "Queued for the operator" in await _result()
    assert all(m["chat_id"] != BOB.id for m in fake_bot.sent)  # nothing sent yet


async def test_approving_sends_it_and_stores_it_in_the_target_chat(two_dms, fake_model, fake_bot):
    fake_model.tool_calls = _to_bob()
    await two_dms.handle_inbound(dm("tell Bob I'm running late", 3))
    [item] = await two_dms.outbox(status="pending")

    done = await two_dms.approve_outbox(item["id"], "Alex says they're 10 minutes late")

    assert done["status"] == "sent"
    assert (fake_bot.sent[-1]["chat_id"], fake_bot.sent[-1]["text"]) == (
        BOB.id, "Alex says they're 10 minutes late"
    )  # fmt: skip
    recent = await get_chat_people_repository().recent_messages(BOB.id, 0, 10)
    assert recent[-1]["direction"] == "out"
    assert recent[-1]["text"] == "Alex says they're 10 minutes late"
    assert (await get_outbox_repository().get(item["id"]))["sent_tg_message_id"] is not None


async def test_a_request_split_over_two_messages_still_names_who_asked(two_dms, fake_model):
    await two_dms.handle_inbound(dm("can you pass something on to Bob?", 3))
    fake_model.tool_calls = _to_bob("i love him")
    await two_dms.handle_inbound(dm("i love him", 4))
    [item] = await two_dms.outbox(status="pending")
    assert item["on_request"] == 1
    assert item["text"] == 'Alex asked me to pass this on: "i love him"'


async def test_a_claimed_request_that_does_not_name_the_target_counts_as_his_own(
    two_dms, fake_model
):
    fake_model.tool_calls = _to_bob("Hope your day is good")
    await two_dms.handle_inbound(dm("what's up", 3))
    [item] = await two_dms.outbox(status="pending")
    assert item["on_request"] == 0 and item["text"] == "Hope your day is good"


async def test_global_wait_off_sends_straight_away(two_dms, fake_model, fake_bot):
    await get_tool_manager().update("message_chat", ToolUpdate(options={"outbox_wait": 0}))
    fake_model.tool_calls = _to_bob()
    await two_dms.handle_inbound(dm("tell Bob I'm running late", 3))
    assert await _result() == "Sent to Bob."
    assert any(m["chat_id"] == BOB.id for m in fake_bot.sent)
    assert await two_dms.outbox(status="pending") == []


async def test_a_chat_set_to_straight_away_skips_the_outbox(two_dms, fake_model, fake_bot):
    await get_chat_repository().update(BOB.id, outreach_direct=1)
    fake_model.tool_calls = _to_bob()
    await two_dms.handle_inbound(dm("tell Bob I'm running late", 3))
    assert await _result() == "Sent to Bob."


async def test_hostile_messages_are_refused(two_dms, fake_model):
    fake_model.tool_calls = _to_bob("I hate you, you smell")
    await two_dms.handle_inbound(dm("tell Bob I hate him", 3))
    assert (await _result()).startswith("That reads as hostile.")
    assert await two_dms.outbox() == []


@pytest.mark.parametrize(
    ("setup", "expected"),
    [
        ("no_outreach", "Bob doesn't want you to message them first."),
        ("blocked", "Bob is blocked. You don't message them."),
        ("manual", "The operator is handling Bob by hand right now. Leave it."),
    ],
)
async def test_people_and_chats_that_must_not_be_messaged(two_dms, fake_model, setup, expected):
    users, chats = get_user_repository(), get_chat_repository()
    if setup == "no_outreach":
        await users.set_no_outreach(BOB.id, True)
    elif setup == "blocked":
        await users.set_access(BOB.id, "blocked")
    else:
        await chats.update(BOB.id, mode="manual")
    fake_model.tool_calls = _to_bob()
    await two_dms.handle_inbound(dm("tell Bob I'm running late", 3))
    assert await _result() == expected


async def test_people_who_never_dmd_him_and_this_chat_cannot_be_targets(two_dms, fake_model):
    fake_model.tool_calls = [("message_chat", {"to": "Zed", "text": "hi", "why": "x"})]
    await two_dms.handle_inbound(dm("say hi to Zed", 3))
    assert (await _result()).startswith("You can only message people who have DM'd you")
    fake_model.tool_calls = [("message_chat", {"to": "Alex", "text": "hi", "why": "x"})]
    await two_dms.handle_inbound(dm("hi", 4))
    assert await _result() == "That's the chat you're in. Just reply here."


async def test_daily_cap_per_target(two_dms, fake_model):
    await get_tool_manager().update("message_chat", ToolUpdate(options={"per_target_day": 1}))
    for n in (3, 4):
        fake_model.tool_calls = _to_bob(f"message {n}", on_request=False)
        await two_dms.handle_inbound(dm(f"hey {n}", n))
    assert await _result() == "You've already messaged Bob enough today."
    assert len(await two_dms.outbox()) == 1


async def test_groups_he_is_in_can_be_messaged_by_title(two_dms, fake_model):
    await two_dms.handle_inbound(group("hello all", 5))
    args = {"to": "Hyena Den", "text": "Game night Friday?", "why": "plans"}
    fake_model.tool_calls = [("message_chat", args)]
    await two_dms.handle_inbound(dm("ask the den about game night", 6))
    [item] = await two_dms.outbox(status="pending")
    assert item["target_chat_id"] == GROUP and item["target_title"] == "Hyena Den"


async def test_rejecting_and_expiring(two_dms, fake_model):
    fake_model.tool_calls = _to_bob()
    await two_dms.handle_inbound(dm("tell Bob I'm running late", 3))
    [item] = await two_dms.outbox(status="pending")
    assert (await two_dms.reject_outbox(item["id"]))["status"] == "rejected"

    fake_model.tool_calls = _to_bob("later", on_request=False)
    await two_dms.handle_inbound(dm("hey", 4))
    assert await get_outbox_repository().expire(before=2**62) == 1
    assert [i["status"] for i in await two_dms.outbox()] == ["expired", "rejected"]


async def test_wary_people_do_not_get_the_tool(two_dms, fake_model):
    await get_relationship_manager().set_trust(ALEX.id, 15, "testing")
    fake_model.tool_calls = _to_bob()
    await two_dms.handle_inbound(dm("tell Bob I'm running late", 3))
    names = {tool.name for tool in fake_model.calls[-1][1].function_tools}
    assert "message_chat" not in names and await two_dms.outbox() == []
