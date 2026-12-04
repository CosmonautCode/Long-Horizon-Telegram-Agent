"""How two people Yeena knows are related (plan 07): the ``note_connection`` tool, the short
"knows" lists for the roster and ``who_is``, and the operator's edits from the Graph tab.

Module-level state: the collaborators, bound by ``SocialManager.tool_specs``. People are found
in any chat (plan 05, policy P3). A link's reason is shown in the console only, never in a
prompt, so nothing said in a private DM is repeated.
"""

from __future__ import annotations

from typing import Any

from pydantic_ai import RunContext

from app.foundation.common_service.clock import now_ms
from app.foundation.common_service.models.tools import ToolRun, context_of
from app.foundation.database_service.repositories import ChatPeopleRepository
from app.mind.social_service.models.deps import SocialDeps

__all__ = [
    "KINDS",
    "add",
    "bind",
    "delete",
    "knows_map",
    "note_connection",
    "update",
]

KINDS = (
    "friend", "close_friend", "partner", "family", "sibling", "parent_child", "coworker",
    "classmate", "roommate", "rival", "ex", "knows",
)  # fmt: skip
_DAY = 86_400_000
_KNOWS_SHOWN = 3
_NO_CHAT = "This only works inside a chat."
_people = ChatPeopleRepository()
_deps: SocialDeps | None = None
Ctx = RunContext[ToolRun | None]


def bind(deps: SocialDeps) -> None:
    global _deps
    _deps = deps


def _kind(value: str) -> str | None:
    kind = value.strip().casefold().replace(" ", "_").replace("-", "_")
    return kind if kind in KINDS else None


def _reason(text: str | None) -> str | None:
    return " ".join((text or "").split())[:120] or None


def _name(person: dict[str, Any], fallback: str) -> str:
    return person["first_name"] or person["username"] or fallback


async def note_connection(ctx: Ctx, person_a: str, person_b: str, kind: str, reason: str) -> str:
    """Remember how two people you know are related to each other, when someone tells you or it
    is clear, e.g. that Alex and Sam are siblings. person_a, person_b: their @username, name or
    nickname. kind: friend, close_friend, partner, family, sibling, parent_child, coworker,
    classmate, roommate, rival, ex or knows. reason: a few words on how you know."""
    where = context_of(ctx)
    if where is None or _deps is None:
        return _NO_CHAT
    chosen = _kind(kind)
    if chosen is None:
        return "Use one of: " + ", ".join(KINDS)
    one, two = await _people.find_known(person_a), await _people.find_known(person_b)
    if one is None or two is None:
        missing = person_a if one is None else person_b
        return f"You don't know anyone called {missing!r}."
    if one["id"] == two["id"]:
        return "That's the same person."
    old = await _deps.links.get_pair(one["id"], two["id"])
    if old and old["kind"] != chosen and now_ms() - old["updated_at"] < _DAY:
        return "You already changed how those two are connected today. Leave it for now."
    await _deps.links.upsert(
        one["id"], two["id"], chosen, _reason(reason), source="yeena",
        source_chat_id=where.chat_id, source_user_id=where.sender_user_id,
    )  # fmt: skip
    return f"Noted: {_name(one, person_a)} and {_name(two, person_b)} ({chosen.replace('_', ' ')})."


def knows_map(links: list[dict[str, Any]]) -> dict[int, list[str]]:
    """``{user_id: ["Sam (sibling)", …]}``, newest first, at most three each."""
    found: dict[int, list[str]] = {}
    for link in links:
        kind = link["kind"].replace("_", " ")
        for me, other in (("user_a", "name_b"), ("user_b", "name_a")):
            names = found.setdefault(link[me], [])
            if len(names) < _KNOWS_SHOWN:
                names.append(f"{link[other]} ({kind})")
    return found


def _checked(kind: str) -> str:
    chosen = _kind(kind)
    if chosen is None:
        raise ValueError("kind must be one of: " + ", ".join(KINDS))
    return chosen


async def add(deps: SocialDeps, user_one: int, user_two: int, kind: str, reason: str | None):
    if user_one == user_two:
        raise ValueError("a link needs two different people")
    link = await deps.links.upsert(user_one, user_two, _checked(kind), _reason(reason),
                                   source="operator")  # fmt: skip
    await deps.audit.add("graph.link_set", target_type="link", target_id=link["id"],
                         detail={"kind": link["kind"]})  # fmt: skip
    return link


async def update(deps: SocialDeps, link_id: int, kind: str, reason: str | None) -> bool:
    changed = await deps.links.update(link_id, _checked(kind), _reason(reason))
    if changed:
        await deps.audit.add("graph.link_set", target_type="link", target_id=link_id,
                             detail={"kind": kind})  # fmt: skip
    return changed


async def delete(deps: SocialDeps, link_id: int) -> bool:
    deleted = await deps.links.delete(link_id)
    if deleted:
        await deps.audit.add("graph.link_deleted", target_type="link", target_id=link_id)
    return deleted
