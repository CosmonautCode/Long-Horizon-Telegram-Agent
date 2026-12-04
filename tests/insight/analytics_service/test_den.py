"""The Overview den: conversations, the pack, and fun facts from real data."""

from app.foundation.common_service.clock import now_ms
from app.insight.analytics_service import get_analytics_manager
from app.insight.analytics_service.functions import den
from app.messaging.conversation_service import get_conversation_manager
from app.messaging.telegram_service.models import InboundMessage, Sender
from app.mind.relationship_service import get_relationship_manager

MIN = 60_000
ALEX = Sender(id=7, username="alex", first_name="Alex")
BOB = Sender(id=8, username="bob", first_name="Bob")


def _m(chat, at, direction="in", sender=7):
    return {"chat_id": chat, "sent_at": at, "direction": direction, "sender_user_id": sender}


def test_conversations_split_on_half_an_hour_of_silence_and_per_chat():
    talks = den.conversations([
        _m(1, 0), _m(1, 5 * MIN, "out", None), _m(1, 50 * MIN), _m(2, 51 * MIN, sender=8),
    ])  # fmt: skip
    assert [(c["chat_id"], c["messages"], c["people"]) for c in talks] == [
        (1, 2, 1),
        (1, 1, 1),
        (2, 1, 1),
    ]


def test_pack_picks_favourite_by_feeling_and_extremes_by_trust():
    def person(uid, trust, feeling, talks=1):
        return {
            "user_id": uid, "name": str(uid), "username": None, "trust": trust, "level": "x",
            "feeling": feeling, "opinion": None, "interactions": talks,
        }  # fmt: skip

    p = den.pack([person(1, 90, 10), person(2, 20, 60), person(3, 50, 60, talks=9)])
    assert (p["highest"]["user_id"], p["lowest"]["user_id"], p["favourite"]["user_id"]) == (1, 2, 3)
    assert p["mean_trust"] == 53.3 and den.favourite([person(4, 50, -5)]) is None
    dangerous = {**person(5, 2, 90), "level": "dangerous"}
    assert den.favourite([dangerous]) is None  # never a favourite, however he feels


def _dm(text, n, sender):
    return InboundMessage(
        update_id=n, chat_id=sender.id, chat_type="private", chat_title=sender.first_name,
        message_id=n, sent_at=now_ms() - (20 - n) * MIN, text=text, model_text=text,
        sender=sender,
    )  # fmt: skip


async def test_den_reports_the_bot_the_pack_and_facts(seeded, fake_model, fake_bot):
    manager = get_conversation_manager()
    fake_model.reply = "heh nice 😂"
    for n in range(3):
        await manager.handle_inbound(_dm(f"hi {n}", n + 1, ALEX))
    await manager.handle_inbound(_dm("yo", 10, BOB))
    relationships = get_relationship_manager()
    await relationships.drain()
    await relationships.set_trust(7, 85, None, feeling=40)

    d = await get_analytics_manager().den(tz_offset_min=0)

    assert d["bot"]["name"] == "Yeena" and d["chats"]["private"] == 2
    assert d["pack"]["highest"]["name"] == "Alex" and d["pack"]["favourite"]["name"] == "Alex"
    assert d["pack"]["lowest"]["name"] == "Bob"
    assert d["facts"]["chattiest"] == {"name": "Alex", "messages": 3}
    assert d["facts"]["top_emoji"] == {"emoji": "😂", "count": 4}
    assert d["facts"]["words_written"] == 12 and d["conversations"]["count"] == 2
    board = d["board"]
    assert board["last_said"]["text"] == "heh nice 😂" and board["last_said"]["type"] == "private"
    assert board["talkers_week"][0] == {"name": "Alex", "messages": 3}
    assert board["today"]["messages"] >= 1 and len(board["hours"]) == 24
    assert board["levels"]["trusted"] == 1 and board["levels"]["stranger"] == 1
