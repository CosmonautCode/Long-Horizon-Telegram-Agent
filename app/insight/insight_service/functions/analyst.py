"""Model calls for insights: a fixed analyst prompt, thinking off, no tools, no profile."""

from __future__ import annotations

import json
import re

from app.agent.llm_service.models import GenerationRequest
from app.agent.llm_service.service import LlmManager
from app.agent.prompt_service.models import ActivePrompt, Persona, Sampling
from app.insight.insight_service.errors import InsightBusy, InsightError

__all__ = ["ask_model", "parse_json"]

_SAMPLING = Sampling(
    temperature=0.2, top_p=0.9, max_tokens=1500, history_turns=0, enable_thinking=False
)


async def ask_model(llm: LlmManager, instructions: str, text: str) -> str:
    """Refuses with ``InsightBusy`` while replies use every model slot."""
    usage = llm.limiter_usage()
    if usage["in_use"] >= usage["capacity"]:
        raise InsightBusy("the model is busy with replies; try again shortly")
    prompt = ActivePrompt(persona=Persona(name="Analyst", text=instructions), sampling=_SAMPLING)
    result = await llm.generate(GenerationRequest(user_text=text, prompt=prompt, use_tools=False))
    return result.output_text


def parse_json(text: str) -> dict:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match is None:
        raise InsightError("the model did not return JSON")
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError as err:
        raise InsightError(f"the model returned invalid JSON: {err}") from err
