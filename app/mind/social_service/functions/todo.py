"""Layer 9, "To-do": the operator's open items, global list first, then this chat's.

Items keep the operator's order; over budget, items at the end of each list are left out.
Only the operator changes the lists for now; tools can be added later without data changes.
"""

from __future__ import annotations

from typing import Any

from app.foundation.common_service.text_budget import fit_lines

__all__ = ["HEADER", "build"]

HEADER = "To-do (set by the operator; work these in when it fits, don't read the list out):"


def build(items: list[dict[str, Any]], *, budget: int) -> tuple[str | None, int]:
    """``(layer text, items left out)``. ``items`` are open items, global first."""
    if not items:
        return None, 0
    lines: list[str] = []
    for scope, title in (("global", "Everywhere:"), ("chat", "In this chat:")):
        texts = [f"- {item['text']}" for item in items if item["scope"] == scope]
        if texts:
            lines.extend([title, *texts])
    kept, _cut = fit_lines(lines, max(0, budget - 20))
    dropped = sum(1 for line in lines[len(kept) :] if line.startswith("- "))
    if not any(line.startswith("- ") for line in kept):
        return None, len(items)
    return "\n".join([HEADER, *kept]), dropped
