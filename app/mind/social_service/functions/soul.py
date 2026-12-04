"""Soul entries: core beliefs Yeena proposes and the operator approves (layer 1).

A proposal is not in the prompt until approved. Soul entries are never summarised or cut.
"""

from __future__ import annotations

from typing import Any

from app.foundation.database_service.errors import RecordNotFound
from app.foundation.database_service.repositories import AuditRepository, SoulRepository
from app.mind.social_service.errors import SoulEntryNotFound

__all__ = [
    "MAX_CHARS",
    "MAX_PENDING",
    "decide",
    "layer",
    "operator_add",
    "overview",
    "propose",
    "seed_once",
]

MAX_CHARS = 200
MAX_PENDING = 3
_STATUSES = {"active", "rejected", "removed"}
_HEADER = "Things that are part of who you are:"


def layer(active: list[dict[str, Any]]) -> str | None:
    if not active:
        return None
    return "\n".join([_HEADER, *(f"#{n} {e['text']}" for n, e in enumerate(active, start=1))])


async def propose(
    soul: SoulRepository, audit: AuditRepository, text: str, turn_id: int | None, chat_id: int
) -> str:
    text = " ".join(text.split())
    if not text or len(text) > MAX_CHARS:
        return f"A soul entry needs 1 to {MAX_CHARS} characters."
    if len(await soul.with_status("pending")) >= MAX_PENDING:
        return "There are already proposals waiting for the operator. Try again later."
    entry = await soul.add(text, status="pending", turn_id=turn_id, chat_id=chat_id)
    await audit.add("soul.proposed", target_type="soul", target_id=entry["id"],
                    detail={"text": text})  # fmt: skip
    return "Saved as a proposal. It becomes part of you once the operator approves it."


async def operator_add(soul: SoulRepository, audit: AuditRepository, text: str) -> dict:
    text = " ".join(text.split())
    if not text or len(text) > MAX_CHARS:
        raise ValueError(f"a soul entry needs 1 to {MAX_CHARS} characters")
    entry = await soul.add(text, status="active")
    await audit.add("soul.added", target_type="soul", target_id=entry["id"])
    return entry


async def decide(soul: SoulRepository, audit: AuditRepository, entry_id: int, status: str) -> dict:
    if status not in _STATUSES:
        raise ValueError(f"status must be one of {sorted(_STATUSES)}")
    try:
        entry = await soul.decide(entry_id, status)
    except RecordNotFound as err:
        raise SoulEntryNotFound(f"no soul entry {entry_id}") from err
    await audit.add(f"soul.{status}", target_type="soul", target_id=entry_id)
    return entry


async def overview(soul: SoulRepository) -> dict[str, list[dict[str, Any]]]:
    return {
        "active": await soul.with_status("active"),
        "pending": await soul.with_status("pending"),
        "history": await soul.all(),
    }


async def seed_once(soul: SoulRepository, audit: AuditRepository, text: str) -> bool:
    """Add ``text`` as an active entry unless an entry with that text ever existed, so an entry
    the operator removed is not added back."""
    if any(entry["text"] == text for entry in await soul.all()):
        return False
    entry = await soul.add(text, status="active")
    await audit.add("soul.added", target_type="soul", target_id=entry["id"], detail={"seed": True})
    return True
