"""Tag memories saved before the privacy tags: link each to the one person it names.

A memory that names exactly one known person is tagged as about them. A memory
that names no one but Yeena himself is general. Any other memory (nobody named,
or several people) is marked ``needs_review``; recall skips it until an operator
tags it on the Memory page.
"""

from __future__ import annotations

import re
from typing import Any

from app.mind.memory_service.functions import store as memory_store

__all__ = ["named_people", "tag_legacy"]

_SELF = re.compile(r"(?<!\w)(yeena|i am|you are|you were)(?!\w)", re.IGNORECASE)


def _names(person: dict[str, Any]) -> set[str]:
    """Username, first name, full name, and the first word of the first name (3+ letters)."""
    first = person.get("first_name") or ""
    full = " ".join(p for p in (first, person.get("last_name")) if p)
    word = first.split()[0] if first.split() and len(first.split()[0]) >= 3 else None
    return {n for n in (person.get("username"), first, full, word) if n}


def named_people(text: str, people: list[dict[str, Any]]) -> set[int]:
    """Ids of the people whose username or name appears in ``text`` as a whole word."""
    found = set()
    for person in people:
        for name in _names(person):
            if re.search(rf"(?<!\w)@?{re.escape(name)}(?!\w)", text, re.IGNORECASE):
                found.add(person["id"])
                break
    return found


def tag_legacy(people: list[dict[str, Any]]) -> dict[str, int]:
    """Tag every untagged memory. Returns how many were linked and how many need review."""
    linked = review = 0
    for memory in memory_store.untagged():
        ids = named_people(memory.content, people)
        if len(ids) == 1:
            memory_store.set_about(memory.id, ids.pop(), needs_review=False)
            linked += 1
        elif not ids and _SELF.search(memory.content):
            memory_store.set_about(memory.id, None, needs_review=False)  # about Yeena himself
            linked += 1
        else:
            memory_store.set_about(memory.id, None, needs_review=True)
            review += 1
    return {"linked": linked, "needs_review": review}
