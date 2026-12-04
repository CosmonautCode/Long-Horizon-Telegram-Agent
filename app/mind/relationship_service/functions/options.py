"""Relationship settings, shown as options on the ``relationship`` tool's card.

Module-level state: the option store. The values apply even when the tool
itself is hidden from the model: hiding the tool stops him looking scores up,
it does not stop tracking.
"""

from __future__ import annotations

from app.foundation.common_service.models.tools import ToolOption
from app.foundation.common_service.tool_options import OptionStore

__all__ = ["TOOL", "store"]

TOOL = "relationship"


def _specs() -> dict[str, list[ToolOption]]:
    return {
        TOOL: [
            ToolOption(key="tracking", label="Track relationships (1 on, 0 off)", default=1,
                       minimum=0, maximum=1, help="Off: no sentiment scores and no reviews."),
            ToolOption(key="review_every", label="Review trust every N messages", default=15,
                       minimum=3, maximum=200),
            ToolOption(key="reviews_per_hour", label="Most reviews per hour (all people)",
                       default=20, minimum=1, maximum=200,
                       help="Reviews use the same model slots as replies, at low priority."),
            ToolOption(key="decay", label="Fade after 30 silent days (1 on, 0 off)", default=1,
                       minimum=0, maximum=1),
        ]
    }  # fmt: skip


store = OptionStore(_specs)
