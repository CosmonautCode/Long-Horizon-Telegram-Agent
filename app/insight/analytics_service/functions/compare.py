"""Compare prompt versions: the same metrics, side by side, per version."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from app.insight.analytics_service.functions import performance as analytics_performance

__all__ = ["DIMENSIONS", "MIN_SAMPLE", "compare"]

DIMENSIONS = {
    "persona": "persona_version_id",
    "sampling": "sampling_version_id",
    "chat_prompt": "chat_prompt_id",
    "thinking": "thinking",
}
MIN_SAMPLE = 30


def compare(
    turns: list[dict[str, Any]], dimension: str, ids: list[int] | None = None
) -> dict[str, Any]:
    """Metrics per value of ``dimension``. ``ids`` limits the groups shown."""
    if dimension not in DIMENSIONS:
        raise ValueError(f"dimension must be one of {sorted(DIMENSIONS)}")
    column = DIMENSIONS[dimension]
    groups: dict[Any, list[dict[str, Any]]] = defaultdict(list)
    for t in turns:
        if t[column] is not None and (ids is None or t[column] in ids):
            groups[t[column]].append(t)
    rows = []
    for key in sorted(groups, key=str):
        metrics = analytics_performance.turn_metrics(groups[key])
        rows.append({"key": key, **metrics, "small_sample": metrics["turns"] < MIN_SAMPLE})
    return {"dimension": dimension, "groups": rows}
