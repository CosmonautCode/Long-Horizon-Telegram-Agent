"""Compose the instructions for one run. This is the one place that builds what the model is told.

Nine layers, top to bottom (``LAYER_ORDER``):

1 soul      persona (left out when the chat prompt mode is ``replace``) + approved soul entries
2 rules     the creator rule + per-chat prompt + operator note for this reply
3 tools     the tools this run offers
4 where     the group, or the private chat
5 who       the sender's profile and how Yeena feels about them
6 people    everyone Yeena knows
7 memories  long-term memories, with who said them
8 recently  the last day's diary headlines, every chat
9 todo      the operator's global and per-chat to-do lists

Layers 4 to 9 arrive already cut to their budgets (``PromptLayers``). Empty layers are
skipped. The Prompt composer calls the same function, so it cannot differ from a real reply.
"""

from __future__ import annotations

from collections.abc import Sequence

from pydantic_ai import Tool

from app.agent.prompt_service.models.prompt import ActivePrompt
from app.foundation.common_service import creator
from app.foundation.common_service.models.prompt_layers import (
    LAYER_ORDER,
    LAYER_TITLES,
    ComposedPrompt,
    LayerView,
    PromptLayers,
)
from app.foundation.common_service.text_budget import estimate_tokens

__all__ = ["compose", "compose_layers", "tools_instructions"]

_TOOLS_INTRO = (
    "Tools you can use. Call one when it actually helps, for example to remember or recall "
    "something, check the time, or look something up. Don't mention tool names or say that "
    "you used a tool; just use what you learn, in your own voice. If a tool says no, accept "
    "it and carry on."
)


def _summary(tool: Tool) -> str:
    """The first paragraph of the tool's description, on one line."""
    first = (tool.description or "").strip().split("\n\n")[0]
    return " ".join(first.split()) or "no description"


def tools_instructions(tools: Sequence[Tool]) -> str | None:
    """One line per tool the run offers. ``None`` when it offers none."""
    if not tools:
        return None
    lines = [f"- {tool.name}: {_summary(tool)}" for tool in tools]
    return "\n".join([_TOOLS_INTRO, *lines])


def _standing_rules() -> str | None:
    """Fixed rules for every chat: who the creator is (only when one is configured)."""
    return creator.CREATOR_RULE if creator.creator_id() is not None else None


def _join(*blocks: str | None) -> str | None:
    text = "\n\n".join(block.strip() for block in blocks if block and block.strip())
    return text or None


def compose_layers(
    prompt: ActivePrompt, layers: PromptLayers, tools: Sequence[Tool] = ()
) -> ComposedPrompt:
    """The system prompt and each layer as built, in ``LAYER_ORDER``."""
    chat_prompt = prompt.chat_prompt
    replace = chat_prompt is not None and chat_prompt.mode == "replace"
    nudge = f"Operator note for this reply only: {prompt.nudge.strip()}" if prompt.nudge else None
    texts = {
        "soul": _join(None if replace else prompt.persona.text, layers.soul),
        "rules": _join(_standing_rules(), chat_prompt.text if chat_prompt else None, nudge),
        "tools": tools_instructions(tools),
        "where": layers.where,
        "who": layers.who,
        "people": layers.people,
        "memories": layers.memories,
        "recently": layers.recently,
        "todo": layers.todo,
    }
    views = [
        LayerView(
            key=key,
            title=LAYER_TITLES[key],
            text=texts[key].strip(),
            tokens=estimate_tokens(texts[key]),
            budget=layers.budgets.get(key),
            dropped=layers.dropped.get(key, 0),
        )
        for key in LAYER_ORDER
        if texts[key] and texts[key].strip()
    ]
    return ComposedPrompt(text="\n\n".join(view.text for view in views), layers=views)


def compose(prompt: ActivePrompt, layers: PromptLayers, tools: Sequence[Tool] = ()) -> str:
    return compose_layers(prompt, layers, tools).text
