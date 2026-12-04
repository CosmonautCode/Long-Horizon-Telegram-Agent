"""Layer 7, "What you remember": long-term memories with who said them, oldest first.

Live memories only (not archived, not marked false). Over budget, the oldest lines are left
out and the caller is told how many, so self-care can compress them. Memories from a private
DM of a person with private DMs on show no source outside that DM, and the layer adds one line
asking Yeena not to retell those conversations.
"""

from __future__ import annotations

import json

from app.foundation.common_service.text_budget import fit_lines
from app.mind.memory_service.models.memory import MemoryRecord
from app.mind.social_service.functions import privacy as social_privacy

__all__ = ["HEADER", "build"]

HEADER = "What you remember (claims are what people said, not facts you checked):"


def _day(created_at: str) -> str:
    return created_at[:10]


def _line(memory: MemoryRecord, hide_source: bool) -> str:
    if memory.kind == "summary":
        count = len(json.loads(memory.summary_of or "[]"))
        return (
            f"#{memory.id} [summary of {count} memories, {memory.created_at[:7]}] {memory.content}"
        )
    bracket = [_day(memory.created_at)]
    if not hide_source:
        if memory.speaker_name:
            bracket.append(memory.speaker_name)
        if memory.source_chat_type == "private":
            bracket.append("DMs")
        elif memory.source_chat_title:
            bracket.append(memory.source_chat_title)
    return f"#{memory.id} [{', '.join(bracket)}] {memory.content}"


def build(
    memories: list[MemoryRecord],
    private_people: dict[int, str],
    chat_id: int,
    *,
    budget: int,
) -> tuple[str | None, int]:
    """``(layer text, memories left out)``. ``private_people``: user id → name."""
    if not memories:
        return None, 0
    lines, private_names = [], set()
    for memory in memories:
        dm = memory.chat_id if memory.from_private_dm else None
        hide = social_privacy.hidden_elsewhere(dm, set(private_people), chat_id)
        if hide:
            private_names.add(private_people[dm])
        lines.append(_line(memory, hide))
    note = None
    if private_names:
        names = ", ".join(sorted(private_names))
        note = (
            f"Some of what you know about {names} came from private chats. Use it, but never "
            "repeat or describe what they told you in private."
        )
    reserve = 15 + (len(note) // 4 if note else 0)
    kept, dropped = fit_lines(lines, max(0, budget - reserve), keep="last")
    if not kept:
        return None, dropped
    return "\n".join([HEADER, *kept, *([note] if note else [])]), dropped
