"""The ``relationship`` tool: Yeena looks up how he sees anyone he knows. Read-only.

Plan 05 (policy P3): anyone he has met, in any chat, by name, @username or nickname.
"""

from __future__ import annotations

from pydantic_ai import RunContext

from app.foundation.common_service.models.tools import ToolRun, ToolSpec, context_of
from app.foundation.database_service.repositories import (
    ChatPeopleRepository,
    RelationshipRepository,
)
from app.mind.relationship_service.functions import block as rel_block
from app.mind.relationship_service.functions import options as rel_options

__all__ = ["relationship", "tool_specs"]

_people = ChatPeopleRepository()
_repo = RelationshipRepository()
Ctx = RunContext[ToolRun | None]


async def _changes(user_id: int) -> list[int]:
    events = await _repo.events(user_id=user_id, limit=3)
    return [e["trust_after"] - e["trust_before"] for e in reversed(events)]


async def relationship(ctx: Ctx, name: str | None = None) -> str:
    """How you feel about someone you know, from any chat: trust, feeling, mood, opinion.
    name: their @username, name or nickname. Leave it out for the person you are talking to."""
    where = context_of(ctx)
    if where is None:
        return "This only works inside a chat."
    if name and name.strip():
        person = await _people.find_known(name)
        if person is None:
            return f"You don't know anyone called {name!r}."
        user_id, label = person["id"], person["first_name"] or person["username"] or name
    elif where.sender_user_id is not None:
        user_id, label = where.sender_user_id, where.sender_name or "them"
    else:
        return "There is no one to look up."
    rel = await _repo.get(user_id)
    if rel is None or not rel.enabled:
        return f"You don't really know {label} yet."
    return f"{label}: {rel_block.describe(rel, await _changes(user_id))}"


def tool_specs() -> list[ToolSpec]:
    options = tuple(rel_options.store.specs()[rel_options.TOOL])
    return [ToolSpec(func=relationship, group="relationships", options=options)]
