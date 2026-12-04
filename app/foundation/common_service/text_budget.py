"""Token estimates and fitting lines into a budget. Shared by the prompt builders.

The estimate is characters / 4, close enough for English chat text and free to compute.
A leaf module: no ``app`` imports.
"""

from __future__ import annotations

__all__ = ["estimate_tokens", "fit_lines"]


def estimate_tokens(text: str | None) -> int:
    return (len(text) + 3) // 4 if text else 0


def fit_lines(lines: list[str], budget: int, *, keep: str = "first") -> tuple[list[str], int]:
    """The lines that fit in ``budget`` tokens, and how many were dropped.

    ``keep="first"`` keeps lines from the start (most important first); ``keep="last"`` keeps
    the newest lines at the end and drops the oldest.
    """
    if budget <= 0:
        return [], len(lines)
    ordered = lines if keep == "first" else list(reversed(lines))
    kept: list[str] = []
    used = 0
    for line in ordered:
        cost = estimate_tokens(line) + 1
        if used + cost > budget:
            break
        kept.append(line)
        used += cost
    if keep == "last":
        kept.reverse()
    return kept, len(lines) - len(kept)
