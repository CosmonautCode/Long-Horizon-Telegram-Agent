"""Layer 8, "Recently": what Yeena has been doing, from every chat.

1. "Today so far": one line per chat active today, built from the messages with no model call:
   how many messages, who wrote, how often he replied, how long ago. Who and when, never what.
2. The last 24 hours of diary headlines (nightly, daytime and his own), newest first.

A private DM's diary entries are left out of other chats when that person keeps DMs private.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.foundation.common_service.text_budget import fit_lines
from app.mind.social_service.functions import privacy as social_privacy

__all__ = ["DAY_MS", "build", "headline", "today_lines"]

DAY_MS = 86_400_000
_HEADER = "Recently (last 24 hours, every chat):"
_TODAY = "Today so far:"
_TODAY_CHATS = 8
_NAMES_SHOWN = 4


def headline(entry: dict[str, Any]) -> str:
    """``- Hyena Den, 2 Dec: first sentence``. A DM shows as ``DM with <name>``."""
    title = entry["chat_title"] or "a chat"
    where = f"DM with {title}" if entry["chat_type"] == "private" else title
    day = datetime.strptime(entry["day"], "%Y-%m-%d").replace(tzinfo=UTC)
    first = entry["text"].strip().split("\n")[0]
    for stop in (". ", "! ", "? "):
        if stop in first:
            first = first.split(stop)[0] + stop.strip()
            break
    return f"- {where}, {day.day} {day.strftime('%b')}: {first}"


def visible(entries: list[dict[str, Any]], private_people: set[int], chat_id: int) -> list[dict]:
    return [
        e
        for e in entries
        if not (
            e["chat_type"] == "private"
            and social_privacy.hidden_elsewhere(e["chat_id"], private_people, chat_id)
        )
    ]


def _ago(ms: int, now: int) -> str:
    minutes = max(0, (now - ms) // 60_000)
    if minutes < 2:
        return "just now"
    if minutes < 60:
        return f"{minutes} min ago"
    return f"{minutes // 60} h ago"


def _people(names: str | None) -> str:
    found = [n for n in (names or "").split(",") if n]
    if not found:
        return "nobody"
    if len(found) <= _NAMES_SHOWN:
        return ", ".join(found)
    return f"{', '.join(found[:_NAMES_SHOWN])} and {len(found) - _NAMES_SHOWN} others"


def today_lines(activity: list[dict[str, Any]], chat_id: int, now: int) -> list[str]:
    """``- The Den (this chat): 40 messages from Alex, Bob; you replied 12 times; 5 min ago``."""
    lines = []
    for row in activity[:_TODAY_CHATS]:
        if not row["incoming"]:
            continue
        title = row["title"] or "a chat"
        where = f"DM with {title}" if row["type"] == "private" else title
        here = " (this chat)" if row["chat_id"] == chat_id else ""
        lines.append(
            f"- {where}{here}: {row['incoming']} messages from {_people(row['people'])}; "
            f"you replied {row['replies']} times; last {_ago(row['last_at'], now)}"
        )
    return lines


def build(
    entries: list[dict[str, Any]],
    private_people: set[int],
    chat_id: int,
    *,
    budget: int,
    today: list[str] | None = None,
) -> tuple[str | None, int]:
    """``(layer text, lines left out)``. ``entries`` newest first; ``today`` from
    ``today_lines``. Today's lines come first, so they are the last to be cut."""
    lines = [_TODAY, *today] if today else []
    shown = visible(entries, private_people, chat_id)
    if shown:
        if today:
            lines.append("Diary:")
        lines += [headline(e) for e in shown]
    if not lines:
        return None, 0
    kept, dropped = fit_lines(lines, max(0, budget - 12))
    return ("\n".join([_HEADER, *kept]) if kept else None), dropped
