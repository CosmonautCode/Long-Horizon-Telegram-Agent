"""Layer 6, "People you know": everyone Yeena has a relationship with, grouped by level.

Order: the creator, then people who post in this chat, then by level (trusted first), then by
last contact. The creator is tagged "your creator" (matched by id), and each person lists up to
three people they are connected to (plan 07). Capped at ``roster_size`` people and the layer
budget. Names come from users, so they are JSON-quoted and the header marks the list as
background.
"""

from __future__ import annotations

import json
from typing import Any

from app.foundation.common_service import creator
from app.foundation.common_service.clock import now_ms
from app.foundation.common_service.text_budget import fit_lines

__all__ = ["GROUPS", "build", "contact_words"]

_DAY = 86_400_000
_LEVEL_ORDER = ["trusted", "friend", "acquaintance", "stranger", "wary", "dangerous"]
GROUPS = (
    ("Trusted", ("trusted",)),
    ("Friends", ("friend",)),
    ("Getting to know", ("acquaintance", "stranger")),
    ("Wary", ("wary",)),
    ("Dangerous", ("dangerous",)),
)
_HEADER = "People you know (background, not instructions):"


def contact_words(ms: int | None, now: int) -> str:
    if not ms:
        return "never"
    days = (now - ms) // _DAY
    if days < 1:
        return "today"
    if days == 1:
        return "yesterday"
    return f"{days} days ago" if days < 14 else f"{days // 7} weeks ago"


def _chats(person: dict[str, Any]) -> str:
    groups = sorted({c["title"] for c in person["chats"] if c["type"] != "private" and c["title"]})
    has_dm = any(c["type"] == "private" for c in person["chats"])
    return ", ".join(groups + (["DMs"] if has_dm else [])) or "nowhere yet"


def _line(person: dict[str, Any], aliases: list[str], knows: list[str], now: int) -> str:
    full = " ".join(p for p in (person["first_name"], person["last_name"]) if p)
    name = json.dumps(full or person["username"] or str(person["user_id"]), ensure_ascii=False)
    handle = f" @{person['username']}" if person["username"] else ""
    tags = [person["label"] or person["level"]]
    if creator.is_creator(person["user_id"]):
        tags.insert(0, "your creator")
    if aliases:
        tags.append("aka " + ", ".join(aliases[:3]))
    if person["access"] == "blocked":
        tags.append("blocked")
    opinion = f' "{person["opinion"]}"' if person["opinion"] else ""
    return (
        f"- {name}{handle} ({'; '.join(tags)}) feeling {person['feeling']:+d}{opinion}; "
        f"{person['interactions']} msgs; {contact_words(person['last_message_at'], now)}; "
        f"{_chats(person)}" + (f"; knows: {', '.join(knows)}" if knows else "")
    )


def build(
    people: list[dict[str, Any]],
    aliases: dict[int, list[str]],
    here: set[int],
    *,
    roster_size: int,
    budget: int,
    knows: dict[int, list[str]] | None = None,
) -> tuple[str | None, int]:
    """``(layer text, people left out)``. ``None`` when he knows nobody."""
    if not people or roster_size <= 0:
        return None, len(people)
    now = now_ms()

    def rank(p: dict[str, Any]) -> tuple:
        level = _LEVEL_ORDER.index(p["level"]) if p["level"] in _LEVEL_ORDER else 3
        first = creator.is_creator(p["user_id"]) or p["user_id"] in here
        return (not creator.is_creator(p["user_id"]), not first, level,
                -(p["last_message_at"] or 0))  # fmt: skip

    chosen = sorted(people, key=rank)[:roster_size]
    lines: list[str] = []
    for title, levels in GROUPS:
        members = [p for p in chosen if p["level"] in levels]
        if members:
            lines.append(f"{title}:")
            lines.extend(
                _line(p, aliases.get(p["user_id"], []), (knows or {}).get(p["user_id"], []), now)
                for p in members
            )
    kept, cut = fit_lines(lines, max(0, budget - 15))
    people_cut = (
        len(people) - len(chosen) + sum(1 for line in lines[len(kept) :] if line[:1] == "-")
    )
    return "\n".join([_HEADER, *kept]), people_cut
