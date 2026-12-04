"""Plan 06 end to end: stickers, joins, reactions, buttons, quotes, dice, pins, follow-ups."""

from app.agent.tool_service import get_tool_manager
from app.foundation.common_service.clock import now_ms
from app.foundation.common_service.models.tools import ToolUpdate
from app.foundation.database_service import (
    get_schedule_repository,
    get_sticker_repository,
    get_tool_call_repository,
)
from app.messaging.conversation_service import get_conversation_manager
from app.messaging.telegram_service.models import (
    ButtonTap,
    InboundMessage,
    ReactionEvent,
    Sender,
    StickerInfo,
)
from app.mind.relationship_service import get_relationship_manager

ALEX = Sender(id=7, username="alex", first_name="Alex")
GROUP = -100


def _dm(text, n, **extra):
    return InboundMessage(
        update_id=n, chat_id=7, chat_type="private", chat_title="Alex", message_id=100 + n,
        sent_at=now_ms(), text=text, model_text=text, sender=ALEX, **extra,
    )  # fmt: skip


async def test_stickers_people_send_are_understood_and_shelved(seeded, fake_model, fake_bot):
    sticker = StickerInfo(file_id="f1", file_unique_id="u1", emoji="😂", set_name="HyenaPack")
    await get_conversation_manager().handle_inbound(
        _dm("[sticker 😂, pack HyenaPack]", 1, kind="sticker", sticker=sticker)
    )
    assert "[sticker 😂, pack HyenaPack]" in fake_model.user_texts()
    shelf = await get_sticker_repository().all()
    assert [(s["emoji"], s["enabled"]) for s in shelf] == [("😂", 0)]  # seen, not approved


async def test_he_sends_an_approved_sticker_and_a_text_only_when_he_writes_one(
    seeded, fake_model, fake_bot
):
    manager = get_conversation_manager()
    assert await manager.add_sticker_pack("https://t.me/addstickers/HyenaPack") == 3
    fake_model.tool_calls = [("send_sticker", {"emoji": "😂"})]
    fake_model.reply = ""
    await manager.handle_inbound(_dm("lol", 1))

    assert fake_bot.stickers_sent and fake_bot.stickers_sent[0][1].startswith("HyenaPack-")
    assert fake_bot.sent == []  # a sticker-only answer sends no empty text


async def test_new_member_in_a_group_gets_a_welcome(seeded, fake_model, fake_bot):
    joined = InboundMessage(
        update_id=1, chat_id=GROUP, chat_type="supergroup", chat_title="Pack", message_id=5,
        sent_at=now_ms(), text="[Alex joined the group]", model_text="[Alex joined the group]",
        sender=ALEX, kind="joined", addressed=True,
    )  # fmt: skip
    reply = await get_conversation_manager().handle_inbound(joined)
    assert reply is not None and fake_bot.sent[-1]["chat_id"] == GROUP


async def test_reactions_on_his_messages_are_feedback_and_nudge_feeling(
    seeded, fake_model, fake_bot
):
    manager = get_conversation_manager()
    reply = await manager.handle_inbound(_dm("hi", 1))
    await get_relationship_manager().drain()
    event = ReactionEvent(chat_id=7, tg_message_id=reply.tg_message_id, user=ALEX, added=("❤",))

    await manager.handle_reaction(event)

    assert (await get_relationship_manager().get(7)).feeling == 1
    await manager.handle_reaction(event.model_copy(update={"added": ("👎",)}))
    assert (await get_relationship_manager().get(7)).feeling == 0


async def test_button_taps_come_back_as_messages_he_answers(seeded, fake_model, fake_bot):
    manager = get_conversation_manager()
    await get_tool_manager().update("ask_with_buttons", ToolUpdate(enabled=True))
    question = {"question": "Rock, paper or scissors?", "choices": ["Rock", "Paper", "Scissors"]}
    fake_model.tool_calls = [("ask_with_buttons", question)]
    await manager.handle_inbound(_dm("let's play", 1))
    data = next(m for m in fake_bot.sent if m["buttons"])["buttons"][0]

    tap = ButtonTap(callback_id="c1", chat_id=7, chat_type="private", data=data, user=ALEX)
    reply = await manager.handle_button(tap)

    assert reply is not None
    assert '[Alex tapped "Rock" on: Rock, paper or scissors?]' in fake_model.user_texts()


async def test_quote_is_sent_with_the_reply(seeded, fake_model, fake_bot):
    fake_bot.texts_by_id[101] = "pizza or tacos tonight?"
    fake_model.tool_calls = [("quote", {"text": "pizza or tacos"})]
    await get_conversation_manager().handle_inbound(_dm("pizza or tacos tonight?", 1))
    assert fake_bot.sent[-1]["quote"] == "pizza or tacos"


async def test_a_quote_telegram_rejects_is_dropped_not_fatal(seeded, fake_model, fake_bot):
    fake_bot.texts_by_id[101] = "pizza or tacos tonight?"
    fake_model.tool_calls = [("quote", {"text": "burgers"})]
    await get_conversation_manager().handle_inbound(_dm("pizza or tacos tonight?", 1))
    assert fake_bot.sent[-1]["text"] == "hello" and fake_bot.sent[-1]["quote"] is None


async def test_dice_and_quiz_polls(seeded, fake_model, fake_bot):
    await get_tool_manager().update("make_poll", ToolUpdate(enabled=True))
    fake_model.tool_calls = [
        ("send_dice", {"kind": "darts"}),
        ("make_poll", {"question": "Capital of France?", "answers": ["Paris", "Lyon"],
                       "correct_answer": "Paris"}),
    ]  # fmt: skip
    manager = get_conversation_manager()
    await manager.handle_inbound(_dm("game time", 1))
    await manager.handle_inbound(_dm("quiz me", 2))
    assert fake_bot.dice == [(7, "🎯")]
    assert fake_bot.polls[0]["correct"] == 0


async def test_follow_up_gives_him_a_fresh_turn_later(seeded, fake_model, fake_bot):
    manager = get_conversation_manager()
    await get_tool_manager().update("follow_up", ToolUpdate(enabled=True))
    fake_model.tool_calls = [("follow_up", {"minutes_from_now": 5, "note": "ask about the exam"})]
    await manager.handle_inbound(_dm("exam tomorrow", 1))
    item = (await get_schedule_repository().list(chat_id=7))[0]
    assert item["kind"] == "follow_up"
    await get_schedule_repository().add(chat_id=7, text="x", send_at=0, kind="follow_up",
                                        note="ask about the exam")  # fmt: skip

    assert await manager.run_due_schedules() >= 1
    assert "[Time for the follow-up you planned: ask about the exam]" in fake_model.user_texts()


async def test_pin_fails_politely_without_admin_rights(seeded, fake_model, fake_bot):
    await get_tool_manager().update("pin", ToolUpdate(enabled=True))
    fake_bot.not_admin_in.add(7)
    fake_model.tool_calls = [("pin", {"text": "Game night is Friday"})]
    reply = await get_conversation_manager().handle_inbound(_dm("pin it", 1))
    assert reply is not None and fake_bot.pinned == []


async def test_pack_descriptions_and_labels_tell_him_what_stickers_show(
    seeded, fake_model, fake_bot
):
    manager = get_conversation_manager()
    await manager.add_sticker_pack("HyenaPack")
    shelf = await get_sticker_repository().all()
    await manager.describe_sticker_pack("HyenaPack", "hyena stickers")
    await manager.set_sticker_note(shelf[0]["file_unique_id"], "hyena laughing")

    sticker = StickerInfo(file_id=shelf[0]["file_id"], file_unique_id=shelf[0]["file_unique_id"],
                          emoji=shelf[0]["emoji"], set_name="HyenaPack")  # fmt: skip
    text = f"[sticker {shelf[0]['emoji']}, pack HyenaPack]"
    await manager.handle_inbound(_dm(text, 1, kind="sticker", sticker=sticker))
    seen = fake_model.user_texts()[-1]
    assert '"hyena laughing", pack HyenaPack (hyena stickers)]' in seen

    fake_model.tool_calls = [("send_sticker", {"emoji": "laughing"})]
    await manager.handle_inbound(_dm("lol", 2))
    calls = await get_tool_call_repository().recent(tool_name="send_sticker")
    assert calls[0]["result_text"].startswith("Sent: ")
    assert "(hyena stickers)" in calls[0]["result_text"]
