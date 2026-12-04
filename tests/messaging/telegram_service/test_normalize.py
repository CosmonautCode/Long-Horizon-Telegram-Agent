from datetime import UTC, datetime
from types import SimpleNamespace

from app.messaging.telegram_service.functions import events
from app.messaging.telegram_service.functions.normalize import (
    is_bot_mentioned,
    to_inbound,
    to_membership,
)

SENT = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)


def _message(text, *, mention=False, reply_from=None, caption=False):
    entities = [SimpleNamespace(type="mention")] if mention else []
    reply = None
    if reply_from is not None:
        reply = SimpleNamespace(message_id=5, from_user=SimpleNamespace(id=reply_from))
    return SimpleNamespace(
        text=None if caption else text,
        caption=text if caption else None,
        entities=[] if caption else entities,
        caption_entities=entities if caption else [],
        parse_entity=lambda _e: "@yeena_bot" if mention else "",
        parse_caption_entity=lambda _e: "@yeena_bot" if mention else "",
        message_id=42,
        date=SENT,
        reply_to_message=reply,
    )


def _update(chat_type, message, chat_id=-100):
    user = SimpleNamespace(
        id=7,
        username="alex",
        first_name="Alex",
        last_name="Smith",
        language_code="en",
        is_bot=False,
    )
    chat = SimpleNamespace(id=chat_id, type=chat_type, title=None, username=None)
    return SimpleNamespace(
        update_id=9, effective_message=message, effective_chat=chat, effective_user=user
    )


def test_group_message_gets_sender_name_prefix_for_the_model():
    inbound = to_inbound(_update("group", _message("hello")), bot_username="yeena_bot", bot_id=1)
    assert inbound.text == "hello"
    assert inbound.model_text == "Alex Smith: hello"
    assert inbound.chat_id == -100 and not inbound.mentions_bot


def test_private_message_has_no_prefix_and_title_is_sender_name():
    inbound = to_inbound(_update("private", _message("hi"), chat_id=7), bot_username="b", bot_id=1)
    assert inbound.model_text == "hi" and inbound.chat_title == "Alex Smith"


def test_mention_is_detected_in_text_and_caption():
    for caption in (False, True):
        message = _message("@yeena_bot hi", mention=True, caption=caption)
        inbound = to_inbound(_update("supergroup", message), bot_username="Yeena_Bot", bot_id=1)
        assert inbound.mentions_bot


def test_reply_to_bot_message_is_detected():
    message = _message("and then?", reply_from=1)
    inbound = to_inbound(_update("group", message), bot_username="yeena_bot", bot_id=1)
    assert inbound.replies_to_bot and inbound.reply_to_message_id == 5


def test_sent_at_is_epoch_milliseconds():
    inbound = to_inbound(_update("private", _message("hi")), bot_username="b", bot_id=1)
    assert inbound.sent_at == int(SENT.timestamp() * 1000)


def test_update_without_text_is_skipped():
    assert to_inbound(_update("private", _message("")), bot_username="b", bot_id=1) is None


def test_mention_check_without_bot_username_is_false():
    assert is_bot_mentioned(_message("@yeena_bot", mention=True), None) is False


def _with_entity(text, entity):
    message = _message(text)
    message.entities = [entity]
    message.parse_entity = lambda e: text[e.offset : e.offset + e.length]
    return message


def test_command_addressed_to_the_bot_counts_as_a_mention():
    command = SimpleNamespace(type="bot_command", offset=0, length=15)
    assert is_bot_mentioned(_with_entity("/roll@Yeena_Bot 2d6", command), "yeena_bot", 1)
    other = SimpleNamespace(type="bot_command", offset=0, length=15)
    assert not is_bot_mentioned(_with_entity("/roll@other_bot x", other), "yeena_bot", 1)


def test_mention_by_user_id_counts_only_for_the_bot():
    mine = SimpleNamespace(type="text_mention", offset=0, length=5, user=SimpleNamespace(id=1))
    theirs = SimpleNamespace(type="text_mention", offset=0, length=5, user=SimpleNamespace(id=2))
    assert is_bot_mentioned(_with_entity("Yeena hi", mine), "yeena_bot", 1)
    assert not is_bot_mentioned(_with_entity("Alex! hi", theirs), "yeena_bot", 1)


def _membership_update(status, is_member=None):
    member = SimpleNamespace(status=status)
    if is_member is not None:
        member.is_member = is_member
    chat = SimpleNamespace(
        id=-100, type="supergroup", title="Pack", full_name="Pack", username=None
    )
    by = SimpleNamespace(
        id=7, username="alex", first_name="Alex", last_name=None, language_code=None, is_bot=False
    )
    changed = SimpleNamespace(chat=chat, new_chat_member=member, from_user=by, date=SENT)
    return SimpleNamespace(update_id=3, my_chat_member=changed)


def test_bot_added_or_removed_becomes_a_membership_event():
    added = to_membership(_membership_update("member"))
    assert (added.chat_id, added.chat_title, added.is_member) == (-100, "Pack", True)
    assert added.changed_by.id == 7
    assert not to_membership(_membership_update("kicked")).is_member
    assert not to_membership(_membership_update("restricted", is_member=False)).is_member
    assert to_membership(SimpleNamespace(update_id=1, my_chat_member=None)) is None


def test_sticker_becomes_a_readable_message():
    message = _message("")
    message.text = None
    message.sticker = SimpleNamespace(
        file_id="f", file_unique_id="u", emoji="😴", set_name="HyenaPack"
    )
    inbound = to_inbound(_update("private", message, chat_id=7), bot_username="b", bot_id=1)
    assert inbound.text == "[sticker 😴, pack HyenaPack]" and inbound.kind == "sticker"
    assert inbound.sticker.file_id == "f"


def test_join_reaction_and_tap_events():
    def user(uid, name, is_bot=False):
        return SimpleNamespace(id=uid, username=None, first_name=name, last_name=None,
                               language_code=None, is_bot=is_bot)  # fmt: skip

    chat = SimpleNamespace(id=-100, type="supergroup", title="Pack", username=None)
    members = [user(5, "Ann"), user(6, "Bo"), user(1, "X", is_bot=True)]
    message = SimpleNamespace(message_id=9, date=SENT, new_chat_members=members)
    joined = SimpleNamespace(update_id=1, effective_chat=chat, effective_message=message)
    event = events.to_joined(joined, bot_id=1)
    assert event.text == "[Ann and Bo joined the group]" and event.addressed

    reaction = SimpleNamespace(message_reaction=SimpleNamespace(
        chat=chat, message_id=3, user=user(5, "Ann"),
        old_reaction=[SimpleNamespace(emoji="👍")], new_reaction=[SimpleNamespace(emoji="❤")],
    ))  # fmt: skip
    assert events.to_reaction(reaction).added == ("❤",)

    tap = SimpleNamespace(callback_query=SimpleNamespace(
        id="c", data="b:1:0", from_user=user(5, "Ann"),
        message=SimpleNamespace(chat=chat, message_id=3),
    ))  # fmt: skip
    assert events.to_button_tap(tap).data == "b:1:0"
