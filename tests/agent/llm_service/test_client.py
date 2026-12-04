"""Provider health check against real HTTP status codes (httpx MockTransport)."""

import httpx
from openai import AsyncOpenAI

from app.agent.llm_service import configure, get_llm_manager
from app.agent.llm_service.functions import client

MODEL = "nvidia/nemotron-3-ultra-550b-a55b"


def _install(handler) -> None:
    client.configure(
        api_key="nvapi-test", base_url="https://x/v1", model=MODEL, timeout=5, max_retries=0
    )
    transport = httpx.MockTransport(handler)
    client._client = AsyncOpenAI(  # the pooled client is the I/O boundary
        api_key="nvapi-test",
        base_url="https://x/v1",
        max_retries=0,
        http_client=httpx.AsyncClient(transport=transport),
    )


def _models(*ids):
    return httpx.Response(
        200,
        json={
            "object": "list",
            "data": [{"id": i, "object": "model", "created": 0, "owned_by": "nvidia"} for i in ids],
        },
    )


async def test_served_model_marks_provider_ready():
    _install(lambda request: _models(MODEL, "other/model"))
    assert (await get_llm_manager().check()).state == "ready"


async def test_unknown_model_marks_model_missing():
    _install(lambda request: _models("other/model"))
    assert (await get_llm_manager().check()).state == "model_missing"


async def test_invalid_key_marks_auth_failed():
    _install(lambda request: httpx.Response(401, json={"error": {"message": "bad key"}}))
    assert (await get_llm_manager().check()).state == "auth_failed"


async def test_connection_error_marks_unreachable():
    def refuse(request):
        raise httpx.ConnectError("refused", request=request)

    _install(refuse)
    assert (await get_llm_manager().check()).state == "unreachable"


def test_missing_key_leaves_provider_unconfigured(settings):
    configure(settings.model_copy(update={"NVIDIA_API_KEY": None}))
    assert client.state().state == "unconfigured"
