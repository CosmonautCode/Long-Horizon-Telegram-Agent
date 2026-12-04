"""The console end to end over HTTP: pages, chat controls, prompts, operator messages, system."""

import pytest
from fastapi.testclient import TestClient

from app.api.routes.pages import PAGES
from app.foundation.database_service import get_diary_repository
from app.main import create_app
from app.messaging.conversation_service import get_conversation_manager
from app.messaging.telegram_service.models import InboundMessage, Sender
from app.mind.relationship_service import get_relationship_manager

GROUP = -1001


@pytest.fixture
def client(settings, fake_model, fake_bot):
    with TestClient(create_app(settings, check_provider=False)) as test_client:
        yield test_client


def _message(client, text, update_id, chat_id=GROUP, mention=True):
    inbound = InboundMessage(
        update_id=update_id,
        chat_id=chat_id,
        chat_type="supergroup",
        chat_title="Pack",
        message_id=update_id,
        sent_at=update_id,
        text=text,
        model_text=text,
        sender=Sender(id=7, first_name="Alex", username="alex"),
        mentions_bot=mention,
    )
    client.portal.call(get_conversation_manager().handle_inbound, inbound)


@pytest.mark.parametrize("path", [p for p in PAGES if p != "/login"] + ["/chats/5", "/turns/1"])
def test_every_page_renders_with_its_module(client, path):
    response = client.get(path)
    assert response.status_code == 200 and 'type="module"' in response.text


def test_stop_controls_over_http(client):
    _message(client, "@yeena_bot hi", 1)
    assert (
        client.post(f"/api/v1/chats/{GROUP}/mode", json={"mode": "manual"}).json()["mode"]
        == "manual"
    )
    stop = client.post(f"/api/v1/chats/{GROUP}/stop").json()
    assert stop["chat"]["mode"] == "paused"
    assert client.post(f"/api/v1/chats/{GROUP}/leave", json={"confirm": "x"}).status_code == 422
    assert (
        client.post(f"/api/v1/chats/{GROUP}/leave", json={"confirm": "Pack"}).json()["mode"]
        == "stopped"
    )


def test_kill_switch_round_trip(client):
    assert client.put("/api/v1/system/kill-switch", json={"paused": True}).json()["bot_paused"]
    assert client.get("/api/v1/system/kill-switch").json() == {"paused": True}


def test_chat_prompt_nudge_and_preview_over_http(client):
    _message(client, "@yeena_bot hi", 1)
    client.put(f"/api/v1/chats/{GROUP}/prompt", json={"mode": "replace", "text": "Only haiku."})
    client.put(f"/api/v1/chats/{GROUP}/nudge", json={"text": "Mention the moon."})
    preview = client.get(f"/api/v1/chats/{GROUP}/preview").json()
    assert preview["text"].startswith("Only haiku.") and "moon" in preview["text"]
    assert len(client.get(f"/api/v1/chats/{GROUP}/prompt").json()) == 1


def test_operator_send_edit_delete_and_rate(client, fake_bot):
    _message(client, "@yeena_bot hi", 1)
    sent = client.post(f"/api/v1/chats/{GROUP}/messages", json={"text": "From a human."}).json()
    assert sent["origin"] == "operator" and sent["status"] == "sent"
    assert client.patch(f"/api/v1/messages/{sent['id']}", json={"text": "Edited."}).json()[
        "edited_at"
    ]
    assert client.post(f"/api/v1/messages/{sent['id']}/feedback", json={"score": -1}).json() == {
        "score": -1
    }
    assert client.delete(f"/api/v1/messages/{sent['id']}").json()["deleted_at"]


def test_draft_and_schedule_over_http(client):
    _message(client, "@yeena_bot hi", 1)
    draft = client.post(f"/api/v1/chats/{GROUP}/drafts", json={}).json()
    assert draft["status"] == "succeeded" and draft["source"] == "draft"
    item = client.post(
        f"/api/v1/chats/{GROUP}/scheduled", json={"text": "Later", "send_at": 9e12}
    ).json()
    assert client.delete(f"/api/v1/scheduled/{item['id']}").json()["status"] == "cancelled"


def test_prompts_versions_over_http(client):
    body = {"persona": {"name": "Y", "text": "Short answers."}, "activate": True}
    created = client.post("/api/v1/prompts/personas", json=body).json()
    personas = client.get("/api/v1/prompts/personas").json()
    assert [p["id"] for p in personas if p["active"]] == [created["id"]]
    bad = {"sampling": {"temperature": 5, "top_p": 1, "max_tokens": 64, "history_turns": 1}}
    assert client.post("/api/v1/prompts/sampling", json=bad).status_code == 422


def test_users_access_and_privacy_delete(client):
    _message(client, "@yeena_bot hi", 1)
    assert client.patch("/api/v1/users/7", json={"access": "blocked"}).json()["access"] == "blocked"
    assert client.post("/api/v1/users/7/delete-data", json={"confirm": "7x"}).status_code == 422
    deleted = client.post("/api/v1/users/7/delete-data", json={"confirm": "@alex"}).json()
    assert deleted["messages"] == 1 and deleted["replies"] == 1


def test_system_endpoints(client):
    assert {c["name"] for c in client.get("/api/v1/system/health").json()["components"]} == {
        "database",
        "model",
        "telegram",
    }
    assert client.post("/api/v1/system/backups").json()["name"].startswith("hyena-")
    assert client.get("/api/v1/system/backups").json()
    assert client.get("/api/v1/system/backups/..%2Fhyena.db").status_code == 404
    assert client.post("/api/v1/system/retention", json={"dry_run": True}).status_code == 200
    assert client.get("/api/v1/system/audit").json()[0]["action"] == "system.backup"


def test_analytics_over_http(client, fake_model):
    _message(client, "@yeena_bot hi", 1)
    assert "today" in client.get("/api/v1/analytics/overview").json()
    assert (
        client.get("/api/v1/analytics/traffic", params={"since": 0, "until": 10**13}).status_code
        == 422
    )


def test_tools_page_data_and_settings_over_http(client):
    overview = client.get("/api/v1/tools").json()
    tools = {t["name"]: t for t in overview["tools"]}
    assert {"save_memory", "search_chat", "relationship", "calculate", "react"} <= set(tools)
    assert tools["save_memory"]["parameters"]["required"] == ["content"]
    assert tools["react"]["enabled"] is False and tools["calculate"]["group"] == "fun"

    changed = client.patch("/api/v1/tools/delete_memory", json={"enabled": False}).json()
    assert changed["enabled"] is False
    assert client.patch("/api/v1/tools/nope", json={"enabled": False}).status_code == 404
    bad = client.patch("/api/v1/tools/list_memories", json={"options": {"limit": 0}})
    assert bad.status_code == 422
    assert client.put("/api/v1/tools/switch", json={"enabled": False}).json()["enabled"] is False
    assert client.get("/api/v1/tools/calls").json() == []
    assert client.get("/api/v1/system/audit", params={"limit": 5}).status_code == 200


def test_relationship_routes_over_http(client):
    _message(client, "@yeena_bot hi", 1)
    client.portal.call(get_relationship_manager().drain)
    people = client.get("/api/v1/relationships").json()
    assert people and people[0]["level"] == "stranger"
    user_id = people[0]["user_id"]

    assert (
        client.put(f"/api/v1/relationships/{user_id}/trust", json={"trust": 101}).status_code == 422
    )
    changed = client.put(f"/api/v1/relationships/{user_id}/trust", json={"trust": 65}).json()
    assert changed["level"] == "friend"
    detail = client.get(f"/api/v1/relationships/{user_id}").json()
    assert detail["events"][0]["kind"] == "operator"
    assert client.get("/api/v1/relationships/424242").status_code == 404
    assert client.get("/api/v1/relationships/stats").json()["levels"] == {"friend": 1}
    guidance = client.put("/api/v1/relationships/guidance", json={"guidance": {"trusted": "Howl."}})
    assert guidance.json()["trusted"] == "Howl."
    assert client.post(f"/api/v1/relationships/{user_id}/reset").json()["trust"] == 30


def test_social_memory_routes_over_http(client):
    _message(client, "@yeena_bot hi", 1)
    composed = client.post("/api/v1/composer", json={"chat_id": GROUP, "user_id": None}).json()
    assert composed["layers"][0]["key"] == "soul" and composed["tools"]

    entry = client.post("/api/v1/soul", json={"text": "I love the moon."}).json()
    assert client.get("/api/v1/soul").json()["active"][0]["text"] == "I love the moon."
    assert client.put(f"/api/v1/soul/{entry['id']}", json={"status": "removed"}).status_code == 200
    assert client.put("/api/v1/soul/999", json={"status": "active"}).status_code == 404

    item = client.post("/api/v1/todos", json={"scope": "chat", "chat_id": GROUP, "text": "Snacks"})
    item_id = item.json()["id"]
    assert client.post("/api/v1/todos", json={"scope": "chat", "text": "x"}).status_code == 422
    patched = client.patch(f"/api/v1/todos/{item_id}", json={"status": "done"}).json()
    assert patched["status"] == "done"
    assert client.delete(f"/api/v1/todos/{item_id}").json() == {"deleted": True}
    assert client.delete(f"/api/v1/todos/{item_id}").status_code == 404

    settings = client.get("/api/v1/memory/settings").json()
    assert settings["roster_size"] == 25
    settings["roster_size"] = 10
    assert client.put("/api/v1/memory/settings", json=settings).json()["roster_size"] == 10
    assert client.get("/api/v1/diary").json() == []
    for page in ("/composer", "/diary"):
        assert client.get(page).status_code == 200


def test_left_chat_can_be_removed_and_diary_entries_deleted(client):
    _message(client, "@yeena_bot hi", 1)
    assert client.post(f"/api/v1/chats/{GROUP}/remove", json={"confirm": "Pack"}).status_code == 409
    entry = client.portal.call(
        get_diary_repository().add, GROUP, "2026-12-03", "manual", "a quiet day", None
    )
    assert client.delete(f"/api/v1/diary/{entry}").json() == {"deleted": True}
    assert client.delete(f"/api/v1/diary/{entry}").status_code == 404

    client.post(f"/api/v1/chats/{GROUP}/leave", json={"confirm": "Pack"})
    assert client.post(f"/api/v1/chats/{GROUP}/remove", json={"confirm": "nope"}).status_code == 422
    removed = client.post(f"/api/v1/chats/{GROUP}/remove", json={"confirm": "Pack"}).json()
    assert removed["removed"] and removed["deleted_messages"] >= 1
    assert client.get(f"/api/v1/chats/{GROUP}").status_code == 404
