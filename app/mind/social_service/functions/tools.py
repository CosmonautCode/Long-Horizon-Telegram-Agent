"""Social memory tools: propose a soul entry, write and search the diary, label a relationship,
note a nickname.

Module-level state: the collaborators, bound by ``SocialManager.tool_specs`` (the tool service
asks for specs before every run). People are found in any chat (plan 05, policy P3).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic_ai import RunContext

from app.foundation.common_service.clock import now_ms
from app.foundation.common_service.models.tools import ToolRun, ToolSpec, context_of
from app.foundation.database_service.repositories import (
    ChatPeopleRepository,
    RelationshipRepository,
)
from app.mind.social_service.functions import diary as social_diary
from app.mind.social_service.functions import soul as social_soul
from app.mind.social_service.functions import worker as social_worker
from app.mind.social_service.models.deps import SocialDeps

__all__ = [
    "LABELS",
    "assign_relationship",
    "bind",
    "note_alias",
    "propose_soul_entry",
    "search_diary",
    "tool_specs",
    "write_diary",
]

LABELS = (
    "best_friend", "close_friend", "friend", "buddy", "acquaintance", "regular", "newcomer",
    "mentor", "student", "collaborator", "crush", "family", "rival", "frenemy", "annoying",
    "troublemaker", "blocked", "ex_friend", "admirer", "stranger",
)  # fmt: skip
_DAY = 86_400_000
_NO_CHAT = "This only works inside a chat."
_people = ChatPeopleRepository()
_relationships = RelationshipRepository()
_deps: SocialDeps | None = None
Ctx = RunContext[ToolRun | None]


def bind(deps: SocialDeps) -> None:
    global _deps
    _deps = deps


async def propose_soul_entry(ctx: Ctx, text: str) -> str:
    """Propose a core belief or something that is part of who you are. Use it very rarely, for
    things that truly define you. The operator must approve it before it counts."""
    where = context_of(ctx)
    if where is None or _deps is None:
        return _NO_CHAT
    return await social_soul.propose(_deps.soul, _deps.audit, text, None, where.chat_id)


async def write_diary(ctx: Ctx, text: str) -> str:
    """Write a short dated note in your diary about something that happened here."""
    where = context_of(ctx)
    if where is None or _deps is None:
        return _NO_CHAT
    day = social_worker.local_day(where.now or now_ms())
    entry = await social_diary.add(_deps, where.chat_id, day, "yeena", text)
    return "Written in your diary." if entry else "Nothing to write."


async def search_diary(
    ctx: Ctx, query: str, person: str | None = None, days: int | None = None
) -> str:
    """Search your diary for things that happened, in any chat.
    person: only entries that mention this name. days: only the last N days."""
    where = context_of(ctx)
    if where is None or _deps is None:
        return _NO_CHAT
    known = await _deps.known.known()
    private = {p["user_id"] for p in known if p["private_dms"]}
    since = now_ms() - days * _DAY if days else 0
    found = await social_diary.search(
        _deps, query, chat_id=where.chat_id, private_people=private, person=person, since=since
    )
    if not found:
        return "Nothing in your diary about that."
    return "\n".join(_entry_line(e) for e in found)


def _entry_line(entry: dict[str, Any]) -> str:
    where = entry["chat_title"] or "a chat"
    where = f"DM with {where}" if entry["chat_type"] == "private" else where
    day = datetime.strptime(entry["day"], "%Y-%m-%d").replace(tzinfo=UTC)
    return f"- {where}, {day.day} {day.strftime('%b %Y')}: {entry['text']}"


async def assign_relationship(ctx: Ctx, name: str, label: str, reason: str) -> str:
    """Say what kind of relationship you have with someone you know.
    label: one of best_friend, close_friend, friend, buddy, acquaintance, regular, newcomer,
    mentor, student, collaborator, crush, family, rival, frenemy, annoying, troublemaker,
    blocked, ex_friend, admirer, stranger. reason: a few words why."""
    label = label.strip().casefold().replace(" ", "_")
    if label not in LABELS:
        return "Use one of: " + ", ".join(LABELS)
    person = await _people.find_known(name)
    if person is None:
        return f"You don't know anyone called {name!r}."
    rel = await _relationships.ensure(person["id"])
    if rel.label_changed_at and now_ms() - rel.label_changed_at < _DAY and rel.label != label:
        return "You already changed how you see them today. Leave it for now."
    await _relationships.update(
        person["id"], label=label, label_reason=" ".join(reason.split())[:80],
        label_changed_at=now_ms(),
    )  # fmt: skip
    return f"Noted: {person['first_name'] or name} is your {label.replace('_', ' ')}."


async def note_alias(ctx: Ctx, name: str, alias: str) -> str:
    """Remember another name someone goes by, e.g. that "Waff" means Waffles."""
    if _deps is None:
        return _NO_CHAT
    alias = " ".join(alias.split()).lstrip("@")
    if not alias or len(alias) > 40:
        return "A nickname needs 1 to 40 characters."
    person = await _people.find_known(name)
    if person is None:
        return f"You don't know anyone called {name!r}."
    if len(await _deps.aliases.for_user(person["id"])) >= 10:
        return "They already have plenty of nicknames."
    await _deps.aliases.add(person["id"], alias, "tool")
    return f"Got it: {alias} is {person['first_name'] or name}."


def tool_specs() -> list[ToolSpec]:
    funcs = (propose_soul_entry, write_diary, search_diary, assign_relationship, note_alias)
    return [
        ToolSpec(func=f, group="social", wary_allowed=f is search_diary) for f in funcs
    ]  # only searching is offered to wary people
