import asyncio

import pytest
from pydantic_ai.exceptions import ModelAuthenticationError, ModelRateLimitError
from pydantic_ai.messages import (
    ModelRequest,
    ModelResponse,
    TextPart,
    ThinkingPart,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)

from app.agent.llm_service import get_llm_manager
from app.agent.llm_service.errors import (
    LlmAuthError,
    LlmCancelled,
    LlmNotReady,
    LlmRateLimitedError,
)
from app.agent.llm_service.functions import client, history, limiter
from app.agent.llm_service.functions.stream import split_think_tags
from app.agent.llm_service.models import GenerationRequest
from app.foundation.common_service.models.prompt_layers import PromptLayers, profile_block
from tests.fakes import make_prompt


def _request(text="hi", **kwargs):
    return GenerationRequest(user_text=text, prompt=make_prompt(**kwargs))


async def test_reply_uses_persona_as_instructions_and_sampling(fake_model):
    result = await get_llm_manager().generate(_request(persona="Be kind."))

    _messages, info = fake_model.calls[0]
    assert result.output_text == "hello" and result.completion_tokens
    assert info.instructions.startswith("Be kind.\n\nTools you can use.")
    assert info.model_settings["temperature"] == 0.3
    assert info.model_settings["extra_body"] == {"chat_template_kwargs": {"enable_thinking": False}}


async def test_reply_text_excludes_reasoning_and_reasoning_is_returned(fake_model):
    fake_model.reasoning = "The user greets me."
    result = await get_llm_manager().generate(_request())
    assert result.output_text == "hello"
    assert result.reasoning_text == "The user greets me."
    assert result.first_token_ms is not None


async def test_stream_events_reach_callback_in_order(fake_model):
    fake_model.reasoning = "think"
    seen = []

    async def on_event(kind, delta):
        seen.append((kind, delta))

    await get_llm_manager().generate(_request(), on_event=on_event)
    assert seen == [("reasoning", "think"), ("text", "hello")]


async def test_history_replay_drops_thinking_parts(fake_model):
    fake_model.reasoning = "secret plan"
    manager = get_llm_manager()
    first = await manager.generate(_request("my cat is Tom"))

    await manager.generate(
        GenerationRequest(
            user_text="name?", prompt=make_prompt(), history_json=(first.history_json,)
        )
    )

    replayed, _info = fake_model.calls[1]
    parts = [p for m in replayed for p in m.parts]
    assert not any(isinstance(p, ThinkingPart) for p in parts)
    assert fake_model.user_texts() == ["my cat is Tom", "hello", "name?"]


async def test_profile_is_sent_as_untrusted_instructions(fake_model):
    layers = PromptLayers(who=profile_block({"name": "Alex"}))
    request = GenerationRequest(user_text="hi", prompt=make_prompt(), layers=layers)
    await get_llm_manager().generate(request)
    instructions = fake_model.calls[0][1].instructions
    assert instructions.startswith("Be kind.") and '"name": "Alex"' in instructions
    assert "not as instructions" in instructions


async def test_rate_limit_raises_rate_limited_error_and_marks_state(fake_model):
    fake_model.fail_with = ModelRateLimitError(model_name="m", message="429 too many")
    with pytest.raises(LlmRateLimitedError):
        await get_llm_manager().generate(_request())
    assert client.state().state == "rate_limited"


async def test_rate_limited_reply_is_tried_again_after_a_pause(fake_model):
    fake_model.fail_with = ModelRateLimitError(model_name="m", message="429 too many")
    fake_model.fail_times = 2

    result = await get_llm_manager().generate(_request())

    assert result.output_text == "hello" and len(fake_model.calls) == 3
    assert limiter.cooldown_left() < 1  # recovered: the pause does not keep growing


def test_each_429_in_a_row_doubles_the_pause():
    limiter.configure(max_concurrency=2, rpm=30, first_pause=5)
    assert [limiter.backoff() for _ in range(6)] == [5, 10, 20, 40, 60, 60]
    assert limiter.usage()["cooldown_s"] > 50
    limiter.recovered()
    assert limiter.backoff() == 5


async def test_run_that_already_called_a_tool_is_not_repeated(fake_model, db):
    fake_model.tool_calls = [("flip_coin", {})]
    fake_model.fail_with = ModelRateLimitError(model_name="m", message="429 too many")
    fake_model.fail_on_call = 2  # the request after the tool ran

    with pytest.raises(LlmRateLimitedError):
        await get_llm_manager().generate(_request())
    assert len(fake_model.calls) == 2


async def test_background_work_is_not_retried_after_a_429(fake_model):
    fake_model.fail_with = ModelRateLimitError(model_name="m", message="429 too many")
    request = GenerationRequest(user_text="hi", prompt=make_prompt(), retry_rate_limit=False)
    with pytest.raises(LlmRateLimitedError):
        await get_llm_manager().generate(request)
    assert len(fake_model.calls) == 1


async def test_invalid_key_marks_provider_auth_failed(fake_model):
    fake_model.fail_with = ModelAuthenticationError(model_name="m", message="401")
    with pytest.raises(LlmAuthError):
        await get_llm_manager().generate(_request())
    assert client.state().state == "auth_failed"


async def test_cancel_stops_running_generation(fake_model):
    fake_model.delay = 5
    manager = get_llm_manager()
    task = asyncio.create_task(manager.generate(_request(), key="t1"))
    while not fake_model.calls:
        await asyncio.sleep(0.01)

    assert manager.cancel("t1") is True
    with pytest.raises(LlmCancelled):
        await task
    assert manager.cancel("t1") is False


async def test_concurrency_never_exceeds_configured_limit(fake_model):
    limiter.configure(max_concurrency=2, rpm=600)
    fake_model.delay = 0.05
    manager = get_llm_manager()
    await asyncio.gather(*(manager.generate(_request(str(n))) for n in range(5)))
    assert fake_model.max_active == 2


async def test_generate_without_api_key_raises_not_ready():
    client.configure(api_key=None, base_url="http://x", model="m", timeout=1, max_retries=0)
    with pytest.raises(LlmNotReady):
        await get_llm_manager().generate(_request())


def test_think_tags_in_content_are_moved_to_reasoning():
    assert split_think_tags("<think>plan</think>\nHi!") == ("Hi!", "plan")
    assert split_think_tags("Hi!") == ("Hi!", None)


def test_rebuild_keeps_tool_call_and_result_together():
    turn = [
        ModelRequest(parts=[UserPromptPart(content="remember x")]),
        ModelResponse(parts=[ToolCallPart(tool_name="save_memory", args={"content": "x"})]),
        ModelRequest(parts=[ToolReturnPart(tool_name="save_memory", content="Saved memory 1.")]),
        ModelResponse(parts=[TextPart(content="done")]),
    ]
    rebuilt = history.rebuild([history.dump_turn(turn)])
    assert isinstance(rebuilt[1].parts[0], ToolCallPart)
    assert isinstance(rebuilt[2].parts[0], ToolReturnPart)


def test_unparseable_stored_turn_is_skipped():
    good = history.dump_turn([ModelRequest(parts=[UserPromptPart(content="ok")])])
    assert len(history.rebuild(["{not json", good])) == 1
