"""Live checks of the NVIDIA endpoint (plan 02, task S1). Needs TLLMX_NVIDIA_API_KEY.

Usage: uv run python -m scripts.nvidia_probe

Prints, for the configured model: whether it is listed, streaming latency and
token use with thinking on and off, whether reasoning arrives in
``reasoning_content``, whether tool calls work, and whether penalties are accepted.
"""

from __future__ import annotations

import asyncio
import json
import time

from openai import APIError, AsyncOpenAI

from app.config import get_settings

__all__ = ["main"]

TOOL = {
    "type": "function",
    "function": {
        "name": "save_memory",
        "description": "Save a useful fact to memory.",
        "parameters": {
            "type": "object",
            "properties": {"content": {"type": "string"}},
            "required": ["content"],
        },
    },
}


async def _stream(client: AsyncOpenAI, model: str, thinking: bool, **extra) -> dict:
    started, first = time.perf_counter(), None
    reasoning, text, usage = [], [], None
    stream = await client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": "In one sentence: why is the sky blue?"}],
        temperature=1,
        top_p=0.95,
        max_tokens=1024,
        stream=True,
        stream_options={"include_usage": True},
        extra_body={"chat_template_kwargs": {"enable_thinking": thinking}},
        **extra,
    )
    async for chunk in stream:
        usage = chunk.usage or usage
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta
        piece = getattr(delta, "reasoning_content", None)
        if piece:
            reasoning.append(piece)
        if delta.content:
            text.append(delta.content)
        if first is None and (piece or delta.content):
            first = time.perf_counter()
    return {
        "first_token_s": round((first or started) - started, 2),
        "total_s": round(time.perf_counter() - started, 2),
        "reasoning_chars": len("".join(reasoning)),
        "text": "".join(text)[:120],
        "usage": usage.model_dump() if usage else None,
    }


async def _tool_call(client: AsyncOpenAI, model: str) -> str:
    response = await client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": "Remember that my cat is called Tom."}],
        tools=[TOOL],
        max_tokens=512,
        extra_body={"chat_template_kwargs": {"enable_thinking": False}},
    )
    calls = response.choices[0].message.tool_calls or []
    return json.dumps([c.function.model_dump() for c in calls]) if calls else "no tool call"


async def _probe() -> None:
    settings = get_settings()
    if settings.NVIDIA_API_KEY is None:
        raise SystemExit("Set TLLMX_NVIDIA_API_KEY in .env first.")
    model = settings.LLM_MODEL
    client = AsyncOpenAI(
        api_key=settings.NVIDIA_API_KEY.get_secret_value(),
        base_url=settings.LLM_BASE_URL,
        timeout=settings.LLM_TIMEOUT_SECONDS,
    )
    checks = {
        "model listed": lambda: _listed(client, model),
        "thinking on": lambda: _stream(client, model, True),
        "thinking off": lambda: _stream(client, model, False),
        "penalties": lambda: _stream(client, model, False, frequency_penalty=0.5),
        "tool call": lambda: _tool_call(client, model),
    }
    for name, check in checks.items():
        try:
            print(f"{name}: {await check()}")
        except APIError as err:
            print(f"{name}: FAILED {type(err).__name__}: {err}")
    await client.close()


async def _listed(client: AsyncOpenAI, model: str) -> bool:
    page = await client.models.list()
    return any(entry.id == model for entry in page.data)


def main() -> None:
    asyncio.run(_probe())


if __name__ == "__main__":
    main()
