from fastapi.testclient import TestClient

from app.agent.prompt_service import get_prompt_manager
from app.main import create_app


def test_app_serves_health_without_an_api_key(settings):
    with TestClient(create_app(settings)) as client:
        live = client.get("/health/live")
        ready = client.get("/health/ready").json()
    model = next(c for c in ready["components"] if c["name"] == "model")
    assert live.status_code == 200 and ready["ready"] is True
    assert model["state"] == "unconfigured"


def test_startup_seeds_persona_once(settings):
    with TestClient(create_app(settings, check_provider=False)) as client:
        client.portal.call(get_prompt_manager().ensure_seeded)
        assert client.portal.call(get_prompt_manager().ensure_seeded) is False
