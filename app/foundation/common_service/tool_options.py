"""Option values for one group of tools, read at call time. Shared by every tool-owning domain.

Each domain keeps one ``OptionStore`` at module level. The tool service pushes the values
saved in the console with ``set``; a tool reads a value, clamped to its spec, with ``get``.
"""

from __future__ import annotations

from collections.abc import Callable

from app.foundation.common_service.models.tools import ToolOption

__all__ = ["OptionStore"]


class OptionStore:
    """Holds option values for the tools of one domain. ``specs`` is called on each read."""

    def __init__(self, specs: Callable[[], dict[str, list[ToolOption]]]):
        self._specs = specs
        self._values: dict[str, dict[str, int]] = {}

    def specs(self) -> dict[str, list[ToolOption]]:
        return self._specs()

    def set(self, values: dict[str, dict[str, int]]) -> None:
        """Replace the values. Values for other domains' tools are kept but never read."""
        self._values = {name: dict(opts) for name, opts in values.items()}

    def reset(self) -> None:
        self._values = {}

    def get(self, tool: str, key: str) -> int:
        spec = next(o for o in self._specs()[tool] if o.key == key)
        value = self._values.get(tool, {}).get(key, spec.default)
        return min(max(value, spec.minimum), spec.maximum)
