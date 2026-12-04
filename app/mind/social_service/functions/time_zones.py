"""People's time zones: Yeena learns where someone lives and can tell their local time."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic_ai import RunContext

from app.foundation.common_service.models.tools import ToolRun, ToolSpec, context_of
from app.foundation.database_service.repositories import ChatPeopleRepository, UserRepository

__all__ = ["set_timezone", "time_for", "tool_specs"]

_people = ChatPeopleRepository()
_users = UserRepository()
Ctx = RunContext[ToolRun | None]


async def _person(ctx: Ctx, name: str) -> tuple[int | None, str]:
    where = context_of(ctx)
    if name.strip().casefold() in {"", "me", "them"} and where and where.sender_user_id:
        return where.sender_user_id, where.sender_name or "them"
    person = await _people.find_known(name)
    if person is None:
        return None, name
    return person["id"], person["first_name"] or person["username"] or name


async def set_timezone(ctx: Ctx, name: str, timezone: str) -> str:
    """Remember someone's time zone when they tell you where they live.
    name: "me" for the person you are talking to, or a name. timezone: an IANA name like
    "Europe/London" or "America/New_York"."""
    try:
        ZoneInfo(timezone.strip())
    except (ZoneInfoNotFoundError, ValueError):
        return f"{timezone!r} is not a time zone name. Use one like 'Europe/Berlin'."
    user_id, label = await _person(ctx, name)
    if user_id is None:
        return f"You don't know anyone called {name!r}."
    await _users.set_timezone(user_id, timezone.strip())
    return f"Noted: {label} lives in {timezone.strip()}."


async def time_for(ctx: Ctx, name: str = "me") -> str:
    """The local time for someone you know, if you know their time zone."""
    user_id, label = await _person(ctx, name)
    if user_id is None:
        return f"You don't know anyone called {name!r}."
    user = await _users.get(user_id)
    if user is None or not user.timezone:
        return f"You don't know where {label} lives yet."
    now = datetime.now(ZoneInfo(user.timezone))
    return f"It's {now.strftime('%A %H:%M')} for {label} ({user.timezone})."


def tool_specs() -> list[ToolSpec]:
    return [
        ToolSpec(func=set_timezone, group="social", wary_allowed=False),
        ToolSpec(func=time_for, group="social"),
    ]
