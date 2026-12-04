import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.messaging.conversation_service import get_conversation_manager
from app.messaging.telegram_service.models import InboundMessage, Sender

GROUP = -1001234567890


@pytest.fixture
def client(settings, fake_model, fake_bot):
    with TestClient(create_app(settings, check_provider=False)) as test_client:
        yield test_client


def _group_message(client, text, update_id):
    inbound = InboundMessage(
        update_id=update_id,
        chat_id=GROUP,
        chat_type="supergroup",
        chat_title="Pack",
        message_id=update_id,
        sent_at=update_id,
        text=text,
        model_text=text,
        sender=Sender(id=7, first_name="Alex"),
        mentions_bot=True,
    )
    client.portal.call(_handle, inbound)


async def _handle(inbound):
    await get_conversation_manager().handle_inbound(inbound)


def test_group_chat_with_negative_id_is_served_by_api(client):
    _group_message(client, "@yeena_bot hi", 1)

    chats = client.get("/api/v1/chats").json()["items"]
    chat = client.get(f"/api/v1/chats/{GROUP}").json()["chat"]
    page = client.get(f"/api/v1/chats/{GROUP}/messages").json()

    assert [c["id"] for c in chats] == [GROUP]
    assert chat["title"] == "Pack" and chat["message_count"] == 2
    assert [m["origin"] for m in page["items"]] == ["bot", "user"]


def test_message_pages_follow_cursor(client):
    for n in range(1, 4):
        _group_message(client, f"@yeena_bot {n}", n)
    first = client.get(f"/api/v1/chats/{GROUP}/messages", params={"limit": 4}).json()
    second = client.get(
        f"/api/v1/chats/{GROUP}/messages",
        params={"limit": 4, "before_id": first["next_before_id"]},
    ).json()
    assert len(first["items"]) == 4 and len(second["items"]) == 2
    assert second["next_before_id"] is None


def test_clear_context_bumps_epoch(client):
    _group_message(client, "@yeena_bot hi", 1)
    body = client.post(f"/api/v1/chats/{GROUP}/context/clear").json()
    assert body["context_epoch"] == 1


def test_unknown_chat_returns_404_envelope(client):
    response = client.get("/api/v1/chats/424242")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "chat_not_found"
    assert response.json()["error"]["request_id"]


def test_ready_reports_model_and_telegram_states(client):
    components = {c["name"]: c for c in client.get("/health/ready").json()["components"]}
    assert components["database"]["ok"] is True
    assert components["model"]["state"] == "unconfigured"
    assert components["telegram"]["state"] == "disabled"
