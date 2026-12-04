"""Plan 10: the den Mini App. Telegram sign-in check, safe data only, who may look, /den."""

import json
import time
from urllib.parse import urlencode

import pytest
from fastapi.testclient import TestClient

from app.api.den import create_den_app
from app.config import get_settings
from app.foundation.common_service import creator
from app.foundation.database_service import get_user_repository
from app.insight.den_service.errors import NotFromTelegram
from app.insight.den_service.functions import init_data
from app.messaging.conversation_service import get_conversation_manager
from app.mind.relationship_service import get_relationship_manager
from tests.mind.social_service.conftest import ALEX, BOB, dm, group

TOKEN = "123456:test-token-for-the-den"
UNSAFE = ("talkers_week", "last_said", "latest_diary", "favourite", "highest", "lowest",
          "chattiest", "opinion")  # fmt: skip


def signed(user_id: int, name: str = "Alex", age_s: int = 0, token: str = TOKEN) -> str:
    fields = {"auth_date": str(int(time.time()) - age_s), "query_id": "AAH",
              "user": json.dumps({"id": user_id, "first_name": name})}  # fmt: skip
    fields["hash"] = init_data.sign(fields, token)
    return urlencode(fields)


@pytest.fixture
def den(seeded, monkeypatch, fake_model, fake_bot):
    monkeypatch.setenv("TLLMX_TELEGRAM_BOT_TOKEN", TOKEN)
    get_settings.cache_clear()
    with TestClient(create_den_app()) as client:
        yield client


def test_signature_is_checked_and_old_data_refused():
    user = init_data.verify(signed(7), TOKEN, max_age_s=60, now_s=int(time.time()))
    assert user["id"] == 7
    for raw in ("", signed(7, token="999:other"), signed(7, age_s=3600),
                signed(7).replace("Alex", "Eve")):  # fmt: skip
        with pytest.raises(NotFromTelegram):
            init_data.verify(raw, TOKEN, max_age_s=60, now_s=int(time.time()))


async def test_people_he_knows_see_safe_numbers_and_their_own_card(den):
    manager = get_conversation_manager()
    await manager.handle_inbound(dm("hi", 1, ALEX))
    await manager.handle_inbound(group("hello pack", 2, BOB))
    await get_relationship_manager().drain()

    response = den.post("/api/den", json={"init_data": signed(ALEX.id), "tz": 60})

    assert response.status_code == 200
    data = response.json()
    assert data["you"]["name"] == "Alex" and data["you"]["feeling"].startswith("I")
    assert data["pack"]["people"] == 2 and len(data["hours"]) == 24
    text = json.dumps(data)
    assert not any(key in text for key in UNSAFE)
    assert "hello pack" not in text and "Bob" not in text  # no messages, no other names


async def test_strangers_blocked_and_forged_requests_are_turned_away(den):
    assert den.post("/api/den", json={"init_data": ""}).status_code == 401
    assert den.post("/api/den", json={"init_data": signed(42, token="1:x")}).status_code == 401
    stranger = den.post("/api/den", json={"init_data": signed(42, "Zed")})
    assert stranger.status_code == 403 and "Say hi" in stranger.json()["detail"]

    await get_conversation_manager().handle_inbound(dm("hi", 1, BOB))
    await get_user_repository().set_access(BOB.id, "blocked")
    blocked = den.post("/api/den", json={"init_data": signed(BOB.id, "Bob")})
    assert blocked.status_code == 403 and blocked.json()["detail"] == "The den is closed to you."


async def test_the_creator_is_always_welcome(den):
    creator.configure(99)
    response = den.post("/api/den", json={"init_data": signed(99, "Maker")})
    assert response.status_code == 200 and response.json()["you"]["creator"] is True


def test_the_page_and_only_its_own_files_are_served(den):
    page = den.get("/")
    assert page.status_code == 200 and "telegram-web-app.js" in page.text
    assert "script-src 'self' https://telegram.org" in page.headers["content-security-policy"]
    assert "/static/den/boot.js" in page.text and den.get("/static/den/boot.js").status_code == 200
    report = {"kind": "error", "message": "x is undefined", "platform": "ios 8.0"}
    assert den.post("/api/den/client-log", json=report).json() == {"ok": True}
    assert den.get("/static/den/den.js").status_code == 200
    assert den.get("/static/den/den_art.js").status_code == 200
    assert den.get("/static/den/../../config.py").status_code == 404
    assert den.get("/api/v1/chats").status_code == 404  # no console routes here


async def test_den_command_sends_the_mini_app_button(seeded, fake_model, fake_bot, monkeypatch):
    monkeypatch.setenv("TLLMX_DEN_URL", "https://den.example.com/")
    monkeypatch.setenv("TLLMX_DEN_LINK", "https://t.me/yeena_bot/den")
    get_settings.cache_clear()
    manager = get_conversation_manager()
    await manager.handle_inbound(dm("/den", 1, ALEX))
    await manager.handle_inbound(group("/den", 2, BOB).model_copy(update={"text": "/den"}))

    dm_button = fake_bot.sent[0]["markup"].inline_keyboard[0][0]
    group_button = fake_bot.sent[1]["markup"].inline_keyboard[0][0]
    assert dm_button.web_app.url == "https://den.example.com/"
    assert group_button.url == "https://t.me/yeena_bot/den" and group_button.web_app is None
    assert fake_model.calls == []  # answered without the model
