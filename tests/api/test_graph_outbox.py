"""Plan 07 over HTTP: the graph, links, the Outbox, and the new chat and user switches."""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.messaging.conversation_service import get_conversation_manager
from tests.mind.social_service.conftest import ALEX, BOB, dm


@pytest.fixture
def client(settings, fake_model, fake_bot):
    with TestClient(create_app(settings, check_provider=False)) as test_client:
        for n, who in enumerate((ALEX, BOB), start=1):
            test_client.portal.call(get_conversation_manager().handle_inbound, dm("hi", n, who))
        yield test_client


def test_graph_and_links_over_http(client):
    bad = client.post("/api/v1/graph/links", json={"user_a": 7, "user_b": 8, "kind": "frenemy"})
    assert bad.status_code == 422

    link = client.post("/api/v1/graph/links", json={"user_a": 7, "user_b": 8, "kind": "sibling"})
    assert link.status_code == 200
    link_id = link.json()["id"]
    assert (
        client.patch(f"/api/v1/graph/links/{link_id}", json={"kind": "friend"}).status_code == 200
    )

    graph = client.get("/api/v1/analytics/graph", params={"since": 0, "until": 2**50}).json()
    stated = [e for e in graph["edges"] if e["kind"] == "stated"]
    assert stated[0]["relation"] == "friend" and {n["id"] for n in graph["nodes"]} >= {0, 7, 8}

    assert client.delete(f"/api/v1/graph/links/{link_id}").status_code == 200
    assert client.delete(f"/api/v1/graph/links/{link_id}").status_code == 404


def test_outbox_over_http(client, fake_model, fake_bot):
    fake_model.tool_calls = [("message_chat", {"to": "Bob", "text": "hello Bob", "why": "x"})]
    client.portal.call(get_conversation_manager().handle_inbound, dm("say hi to Bob", 3))

    [item] = client.get("/api/v1/outbox", params={"status": "pending"}).json()
    sent = client.post(f"/api/v1/outbox/{item['id']}/approve", json={})
    assert sent.status_code == 200 and sent.json()["status"] == "sent"
    assert client.post(f"/api/v1/outbox/{item['id']}/reject").status_code == 409
    assert client.post("/api/v1/outbox/999/approve", json={}).status_code == 404


def test_chat_and_user_switches(client):
    chat = client.patch(f"/api/v1/chats/{BOB.id}", json={"outreach_direct": True}).json()
    assert chat["outreach_direct"] is True
    user = client.patch(f"/api/v1/users/{BOB.id}", json={"no_outreach": True}).json()
    assert user["no_outreach"] is True
