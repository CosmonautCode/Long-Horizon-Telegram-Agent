"""Console security: host allowlist, cross-origin writes, JSON-only writes, token login, CSP."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.main import create_app

TEMPLATES = Path(__file__).resolve().parents[2] / "app" / "web" / "templates"


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings, check_provider=False)) as test_client:
        yield test_client


def test_wrong_host_header_is_rejected(client):
    response = client.get("/api/v1/chats", headers={"Host": "evil.example"})
    assert response.status_code == 400 and response.json()["error"]["code"] == "bad_host"


def test_cross_origin_post_is_rejected(client):
    response = client.put(
        "/api/v1/system/kill-switch",
        json={"paused": True},
        headers={"Origin": "https://evil.example"},
    )
    assert response.status_code == 403


def test_form_encoded_write_is_rejected(client):
    response = client.post(
        "/api/v1/tags",
        content="name=x",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert response.status_code == 415


def test_same_origin_json_write_is_accepted(client):
    response = client.post(
        "/api/v1/tags", json={"name": "vip"}, headers={"Origin": "http://testserver"}
    )
    assert response.status_code == 200


def test_every_response_carries_a_strict_csp(client):
    csp = client.get("/").headers["content-security-policy"]
    assert "script-src 'self'" in csp and "unsafe-eval" not in csp


def test_admin_token_gates_pages_and_api(settings):
    secured = settings.model_copy(update={"ADMIN_TOKEN": SecretStr("s3cret")})
    with TestClient(create_app(secured, check_provider=False)) as client:
        assert client.get("/api/v1/chats").status_code == 401
        assert client.get("/chats", follow_redirects=False).headers["location"] == "/login"
        assert client.post("/api/v1/auth/login", json={"token": "nope"}).status_code == 401
        assert client.post("/api/v1/auth/login", json={"token": "s3cret"}).status_code == 200
        assert client.get("/api/v1/chats").status_code == 200


def test_network_bind_without_token_refuses_to_start(settings):
    with pytest.raises(RuntimeError, match="ADMIN_TOKEN"):
        create_app(settings.model_copy(update={"WEB_HOST": "0.0.0.0"}))


def test_message_text_is_never_rendered_as_html():
    for template in TEMPLATES.glob("*.html"):
        assert "|safe" not in template.read_text(encoding="utf-8").replace(" ", "")
    scripts = (TEMPLATES.parent / "static" / "js").rglob("*.js")
    assert not any("innerHTML" in path.read_text(encoding="utf-8") for path in scripts)
