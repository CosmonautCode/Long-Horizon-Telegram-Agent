"""Agent tools over chat history, and who people are. Read-only.

``search_chat`` and ``chat_recap`` read the current chat by default. With ``chat`` they read
another chat Yeena is in, under the rules in ``other_chat`` (no left chats, not for wary or
dangerous people, private DMs stay private). Outside a reply (playground, insights) they
answer that they are not available.
"""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic_ai import RunContext

from app.foundation.common_service import creator
from app.foundation.common_service.clock import now_ms
from app.foundation.common_service.models.tools import ToolOption, ToolRun, ToolSpec, context_of
from app.foundation.common_service.tool_options import OptionStore
from app.foundation.database_service.repositories import (
    ChatPeopleRepository,
    MessageQueryRepository,
    PersonLinkRepository,
)
from app.messaging.chat_service.functions import other_chat as chat_other

__all__ = ["chat_recap", "options", "search_chat", "tool_specs", "who_is"]

_people = ChatPeopleRepository()
_queries = MessageQueryRepository()
_links = PersonLinkRepository()
_TEXT_CHARS = 200
_HOUR = 3_600_000
_DAY = 24 * _HOUR
_NO_CHAT = "This only works inside a chat."
Ctx = RunContext[ToolRun | None]


def _specs() -> dict[str, list[ToolOption]]:
    return {
        "search_chat": [
            ToolOption(key="max_results", label="Most results", default=5, minimum=1, maximum=20)
        ],
        "chat_recap": [
            ToolOption(
                key="max_hours",
                label="Longest look back (hours)",
                default=24,
                minimum=1,
                maximum=168,
            ),
            ToolOption(
                key="max_messages", label="Most messages", default=40, minimum=5, maximum=200
            ),
        ],
    }


options = OptionStore(_specs)


def _short(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= _TEXT_CHARS else text[: _TEXT_CHARS - 1] + "…"


def _when(ms: int | None) -> str:
    if not ms:
        return "unknown"
    return datetime.fromtimestamp(ms / 1000, tz=UTC).strftime("%Y-%m-%d %H:%M UTC")


def _ago(ms: int | None) -> str:
    if not ms:
        return "never"
    days = (now_ms() - ms) // _DAY
    return "today" if days < 1 else f"{days} day{'s' if days != 1 else ''} ago"


def _headed(reach: chat_other.Reach, lines: list[str]) -> str:
    return "\n".join(lines if reach.here else [f"In {reach.label}:", *lines])


async def search_chat(
    ctx: Ctx, query: str, limit: int | None = None, chat: str | None = None
) -> str:
    """Search messages by words, to recall what was said or agreed. chat: leave it out for this
    chat, or give a person's name (your DM with them) or a group's name to search there, e.g.
    when someone mentions something that happened in another chat."""
    where = context_of(ctx)
    if where is None:
        return _NO_CHAT
    reach = await chat_other.resolve(where, chat)
    if isinstance(reach, str):
        return reach
    most = options.get("search_chat", "max_results")
    rows = await _queries.search(query, chat_id=reach.chat_id, limit=min(limit or most, most))
    if not rows:
        return f"Nothing found in {reach.label}."
    people = await _people.in_chat(reach.chat_id)
    names = {p["id"]: p["first_name"] or p["username"] for p in people}
    lines = []
    for row in rows:
        who = "you" if row["direction"] == "out" else names.get(row["sender_user_id"], "someone")
        text = (row.get("snippet") or row["text"]).replace("[[", "").replace("]]", "")
        lines.append(f"{_when(row['sent_at'])} {who}: {_short(text)}")
    return _headed(reach, lines)


async def chat_recap(ctx: Ctx, hours: int = 6, chat: str | None = None) -> str:
    """Who said what over the last few hours, oldest first. chat: leave it out for this chat, or
    give a person's name (your DM with them) or a group's name to catch up on that chat."""
    where = context_of(ctx)
    if where is None:
        return _NO_CHAT
    reach = await chat_other.resolve(where, chat)
    if isinstance(reach, str):
        return reach
    hours = min(max(1, hours), options.get("chat_recap", "max_hours"))
    limit = options.get("chat_recap", "max_messages")
    rows = await _people.recent_messages(reach.chat_id, now_ms() - hours * _HOUR, limit)
    if not rows:
        return f"Nothing was said in {reach.label} in the last {hours} hours."
    lines = [
        f"{_when(r['sent_at'])} {'you' if r['direction'] == 'out' else r['who']}: "
        f"{_short(r['text'])}"
        for r in rows
    ]
    return _headed(reach, lines)


async def who_is(ctx: Ctx, name: str) -> str:
    """Basic facts about anyone you know, from any chat: name, how long they've been around,
    how much they post, and who they are connected to. Background only. Name is their
    @username, name or nickname."""
    where = context_of(ctx)
    if where is None:
        return _NO_CHAT
    person = await _people.find_known(name)
    if person is None:
        return f"You don't know anyone called {name!r}."
    full = " ".join(p for p in (person["first_name"], person["last_name"]) if p) or "no name"
    handle = f"@{person['username']}" if person["username"] else "no username"
    made = " Your creator." if creator.is_creator(person["id"]) else ""
    return (
        f"{full} ({handle}).{made} First seen {_ago(person['first_seen_at'])}. "
        f"{person['messages']} messages in all, last one {_ago(person['last_message_at'])}."
        + await _connections(person["id"])
    )


async def _connections(user_id: int) -> str:
    found = []
    for link in await _links.all():
        if user_id in (link["user_a"], link["user_b"]):
            other = link["name_b"] if link["user_a"] == user_id else link["name_a"]
            found.append(f"{other} ({link['kind'].replace('_', ' ')})")
    return f" Connected to: {', '.join(found)}." if found else ""


def tool_specs() -> list[ToolSpec]:
    specs = options.specs()
    return [
        ToolSpec(func=f, group="chat", options=tuple(specs.get(f.__name__, [])))
        for f in (search_chat, chat_recap, who_is)
    ]
