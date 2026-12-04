"""LlmManager facade: provider state, reply generation and cancellation."""

from __future__ import annotations

from app.agent.llm_service.errors import (
    LlmAuthError,
    LlmCancelled,
    LlmContextTooLong,
    LlmError,
    LlmGenerationError,
    LlmModelNotFoundError,
    LlmNotReady,
    LlmRateLimitedError,
    LlmTimeoutError,
    LlmUnavailableError,
)
from app.agent.llm_service.functions import client as llm_client
from app.agent.llm_service.functions import generate as llm_generate
from app.agent.llm_service.functions import history as llm_history
from app.agent.llm_service.functions import inflight as llm_inflight
from app.agent.llm_service.functions import instructions as llm_instructions
from app.agent.llm_service.functions import limiter as llm_limiter
from app.agent.llm_service.functions import toolset as llm_toolset
from app.agent.llm_service.models.generation import (
    DeltaCallback,
    GenerationRequest,
    GenerationResult,
    ModelState,
)
from app.agent.prompt_service.models.prompt import ActivePrompt
from app.foundation.common_service.models.prompt_layers import ComposedPrompt, PromptLayers
from app.foundation.common_service.models.tools import ToolContext

__all__ = [
    "DeltaCallback",
    "LlmAuthError",
    "LlmCancelled",
    "LlmContextTooLong",
    "LlmError",
    "LlmGenerationError",
    "LlmManager",
    "LlmModelNotFoundError",
    "LlmNotReady",
    "LlmRateLimitedError",
    "LlmTimeoutError",
    "LlmUnavailableError",
]


class LlmManager:
    """Orchestrates the hosted model; stateless."""

    async def check(self) -> ModelState:
        return await llm_client.check()

    def state(self) -> ModelState:
        return llm_client.state()

    def limiter_usage(self) -> dict[str, float]:
        return llm_limiter.usage()

    async def generate(
        self,
        request: GenerationRequest,
        *,
        key: str | None = None,
        on_event: DeltaCallback | None = None,
    ) -> GenerationResult:
        context = request.tool_run.context if request.tool_run else None
        return await llm_generate.generate(
            request, llm_toolset.current(context), key=key, on_event=on_event
        )

    def tool_names(self, context: ToolContext | None = None) -> list[str]:
        """The tools a run for the person in ``context`` would offer."""
        return [tool.name for tool in llm_toolset.current(context)]

    def compose_instructions(
        self, prompt: ActivePrompt, layers: PromptLayers, context: ToolContext | None = None
    ) -> ComposedPrompt:
        """Exactly the system prompt a reply would get, layer by layer (Prompt composer)."""
        return llm_instructions.compose_layers(prompt, layers, llm_toolset.current(context))

    def exchange_history(self, user_texts: list[str], reply_text: str) -> str:
        """History JSON for an operator-written turn, so the model remembers it."""
        return llm_history.dump_exchange(user_texts, reply_text)

    def cancel(self, key: str) -> bool:
        return llm_inflight.cancel(key)

    async def close(self) -> None:
        await llm_client.close()
