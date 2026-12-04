import pytest
from telegram.error import Forbidden

from app.messaging.telegram_service import get_telegram_manager
from app.messaging.telegram_service.errors import TelegramNotRunning, TelegramSendError
from app.messaging.telegram_service.functions import bot
from app.messaging.telegram_service.functions.send import split_text
from app.messaging.telegram_service.models.callbacks import TelegramCallbacks


def test_short_text_is_one_part():
    assert split_text("hello") == ["hello"]


def test_long_text_splits_on_word_breaks_within_limit():
    text = " ".join(["word"] * 2000)
    parts = split_text(text)
    assert len(parts) > 1
    assert all(0 < len(p) <= 4096 for p in parts)
    assert " ".join(parts) == text


def test_unbroken_text_splits_at_the_limit():
    assert [len(p) for p in split_text("x" * 5000)] == [4096, 904]


async def test_reply_longer_than_4096_chars_is_sent_in_parts(fake_bot):
    ids = await get_telegram_manager().send_text(5, "a " * 3000, reply_to=42)
    assert len(ids) == 2 == len(fake_bot.sent)
    assert fake_bot.sent[0]["reply_to"] == 42 and fake_bot.sent[1]["reply_to"] is None


async def test_telegram_refusal_becomes_send_error(fake_bot):
    fake_bot.fail_send = Forbidden("bot was blocked by the user")
    with pytest.raises(TelegramSendError):
        await get_telegram_manager().send_text(5, "hi")


async def test_send_without_running_bot_raises_not_running():
    with pytest.raises(TelegramNotRunning):
        await get_telegram_manager().send_text(5, "hi")


async def test_start_without_token_stays_disabled():
    bot.configure(None)
    state = await get_telegram_manager().start(TelegramCallbacks(on_message=lambda inbound: None))
    assert state.state == "disabled"
