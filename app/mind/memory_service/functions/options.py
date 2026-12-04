"""Settings the memory tools read. Module-level state: the env default and the option store."""

from __future__ import annotations

from app.foundation.common_service.models.tools import ToolOption
from app.foundation.common_service.tool_options import OptionStore

__all__ = ["configure", "option_specs", "reset", "store"]

_default_top_k = 5


def configure(top_k: int) -> None:
    """The env default for search results. A value saved in the console wins."""
    global _default_top_k
    _default_top_k = max(1, top_k)


def option_specs() -> dict[str, list[ToolOption]]:
    return {
        "save_memory": [
            ToolOption(
                key="max_chars",
                label="Longest memory (characters)",
                default=1000,
                minimum=50,
                maximum=10_000,
                help="Longer memories are refused, so the model must save a shorter note.",
            )
        ],
        "search_memories": [
            ToolOption(
                key="top_k",
                label="Results by default",
                default=_default_top_k,
                minimum=1,
                maximum=50,
                help="Used when the model gives no limit.",
            ),
            ToolOption(
                key="max_results",
                label="Most results per search",
                default=20,
                minimum=1,
                maximum=100,
                help="Caps the limit the model asks for.",
            ),
        ],
        "list_memories": [
            ToolOption(
                key="limit",
                label="Memories listed by default",
                default=10,
                minimum=1,
                maximum=100,
                help="Used when the model gives no limit. Also the most it may ask for.",
            )
        ],
    }


store = OptionStore(option_specs)


def reset() -> None:
    global _default_top_k
    _default_top_k = 5
    store.reset()
