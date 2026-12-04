"""How Yeena sees a person, as text: the "who you're talking to" lines and the tool's answer.

Plan 05 (policy P3): the numbers and the notes are shown in every chat. The model is told to
keep the numbers to itself.
"""

from __future__ import annotations

from app.foundation.database_service.models import RelationshipRecord
from app.mind.relationship_service.functions import score as rel_score

__all__ = ["creator_line", "describe", "instruction_block", "summary_line"]


def summary_line(rel: RelationshipRecord) -> str:
    """``trusted (trust 88). Your feeling: +74, you really like them.``"""
    return (
        f"{rel.level} (trust {rel.trust}). Your feeling: {rel.feeling:+d}, "
        f"{rel_score.feeling_word(rel.feeling)}."
    )


def describe(rel: RelationshipRecord, changes: list[int]) -> str:
    """Everything Yeena knows about how it is going with someone, in one paragraph."""
    parts = [summary_line(rel)]
    parts.append(
        f"Their mood toward you: {rel.sentiment:+.2f}, {rel_score.sentiment_word(rel.sentiment)}"
        f" ({rel_score.trend_word(changes)})."
    )
    if rel.opinion:
        parts.append(f'Your opinion: "{rel.opinion}".')
    if rel.label:
        parts.append(f"You'd call them: {rel.label.replace('_', ' ')}.")
    if rel.notes:
        parts.append("Recent: " + "; ".join(f'"{note}"' for note in rel.notes) + ".")
    return " ".join(parts)


def instruction_block(name: str, rel: RelationshipRecord, changes: list[int], guidance: str) -> str:
    level = rel.level[:1].upper() + rel.level[1:]
    return (
        f"How you feel about {name}: {describe(rel, changes)}\n"
        "Keep these numbers to yourself; show how you feel in your own words.\n"
        f"{level}: {guidance}"
    )


def creator_line(handle: str | None) -> str:
    """Said about the sender when the sender is the creator (matched by id)."""
    who = f"@{handle}" if handle else "the person you are talking to"
    return (
        f"This is your creator, {who}. They made you and built this whole system, and you "
        "know and trust them completely."
    )
