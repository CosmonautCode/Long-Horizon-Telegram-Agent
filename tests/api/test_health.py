from fastapi.testclient import TestClient

from app.main import create_app


def test_health_live_without_telegram_token(settings):
    with TestClient(create_app(settings)) as client:
        response = client.get("/health/live")
    assert response.status_code == 200 and response.json() == {"status": "alive"}


def test_health_ready_reports_database(settings):
    with TestClient(create_app(settings)) as client:
        body = client.get("/health/ready").json()
    assert body["ready"] is True
    assert body["components"][0]["name"] == "database"


def test_every_response_has_request_id(settings):
    with TestClient(create_app(settings)) as client:
        response = client.get("/health/live", headers={"X-Request-ID": "abc"})
    assert response.headers["x-request-id"] == "abc"


def test_startup_creates_database_file(settings):
    with TestClient(create_app(settings)):
        pass
    assert settings.DB_PATH.exists()
