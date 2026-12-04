"""Memory lifecycle: live vs archived, self-care summaries, and operator corrections.

Self-care never deletes: it archives the originals behind a summary, so nothing is lost and a
bad summary can be undone. A memory marked false leaves the prompt and every search.
"""

from __future__ import annotations

import json
from contextlib import closing

from app.mind.memory_service.functions import store as memory_store
from app.mind.memory_service.models.memory import MemoryRecord

__all__ = ["archive", "live", "mark_false", "summarise", "unarchive"]


def live(*, include_archived: bool = False) -> list[MemoryRecord]:
    """Memories the model may see, oldest first: not marked false, not archived (by default)."""
    return [
        m
        for m in memory_store.all_memories()
        if not m.marked_false and (include_archived or not m.archived)
    ]


def _set(ids: list[int], column: str, value: int) -> int:
    if not ids:
        return 0
    marks = ",".join("?" * len(ids))
    with closing(memory_store.connect()) as conn, conn:
        cursor = conn.execute(f"UPDATE memories SET {column} = ? WHERE id IN ({marks})",
                              (value, *ids))  # fmt: skip
    return cursor.rowcount


def archive(ids: list[int]) -> int:
    return _set(ids, "archived", 1)


def unarchive(ids: list[int]) -> int:
    return _set(ids, "archived", 0)


def mark_false(memory_id: int, value: bool) -> bool:
    return _set([memory_id], "marked_false", int(value)) > 0


def summarise(text: str, embedding: bytes, originals: list[int], about_user_id: int | None) -> int:
    """Store a self-care summary and archive the memories it replaces in the prompt."""
    summary_id = memory_store.add(
        text, embedding, "self-care", kind="summary", summary_of=json.dumps(originals),
        about_user_id=about_user_id,
    )  # fmt: skip
    archive(originals)
    return summary_id
