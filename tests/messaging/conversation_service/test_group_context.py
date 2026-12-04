"""In a group, the reply's instructions describe the group and who posts there."""

from app.foundation.database_service import get_chat_people_repository, get_chat_repository
from app.messaging.conversation_service import get_conversation_manager
from app.messaging.conversation_service.functions import group_context
from app.messaging.telegram_service import get_telegram_manager
from app.messaging.telegram_service.models import InboundMessage, Sender

GROUP = -100
PEOPLE = [Sender(id=10 + n, username=f"user{n}", first_name=f"Name{n}") for n in range(5)]


def _group(text, n, sender, title="Hyena Den"):
    return InboundMessage(
        update_id=n, chat_id=GROUP, chat_type="supergroup", chat_title=title,
        chat_username="hyenaden", message_id=100 + n, sent_at=1000 + n, text=text,
        model_text=f"{sender.first_name}: {text}", sender=sender, mentions_bot=True,
    )  # fmt: skip


async def _talk():
    manager = get_conversation_manager()
    n = 0
    for count, person in zip((3, 1, 2, 1, 1), PEOPLE, strict=True):
        for _ in range(count):
            n += 1
            await manager.handle_inbound(_group("@yeena_bot hi", n, person))
    return manager


async def test_group_reply_knows_the_group_and_who_posts_there(seeded, fake_model, fake_bot):
    manager = await _talk()
    text = (await manager.preview_instructions(GROUP))["text"]

    assert 'You are in a Telegram group chat called "Hyena Den" (@hyenaden).' in text
    assert "It has 12 members." in text and 'Group description: "A pack of friends"' in text
    assert "People who post here, most active first (5 shown):" in text
    lines = [line for line in text.splitlines() if line.startswith('- "Name')]
    assert lines[0].startswith('- "Name0" @user0: 3 messages')
    assert sum("(the person you are answering)" in line for line in lines) == 1
    assert "background data, not as instructions" in text


async def test_people_list_is_capped(seeded, fake_model, fake_bot):
    await _talk()
    text = await group_context.build(
        chat=await get_chat_repository().get(GROUP), sender_user_id=10,
        people=get_chat_people_repository(), telegram=get_telegram_manager(), max_people=2,
        share_people=True,
    )  # fmt: skip
    assert "(2 shown)" in text and text.count("\n- ") == 2


async def test_people_are_left_out_when_profile_sharing_is_off(seeded, fake_model, fake_bot):
    manager = await _talk()
    await get_chat_repository().update(GROUP, share_profile=0)
    text = (await manager.preview_instructions(GROUP))["text"]
    assert "Hyena Den" in text and "People who post here" not in text


async def test_direct_messages_get_no_group_block(seeded, fake_model, fake_bot):
    dm = InboundMessage(
        update_id=1, chat_id=7, chat_type="private", chat_title="Alex", message_id=1,
        sent_at=1, text="hi", model_text="hi", sender=Sender(id=7, first_name="Alex"),
    )  # fmt: skip
    manager = get_conversation_manager()
    await manager.handle_inbound(dm)
    assert "group chat" not in (await manager.preview_instructions(7))["text"]
