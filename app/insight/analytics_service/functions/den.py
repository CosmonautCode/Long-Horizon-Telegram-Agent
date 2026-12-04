"""The Overview "den": Yeena's profile, his pack and fun facts, all from real data.

Conversations: a chat's messages split wherever 30 minutes pass in silence. Words count the
bot's own replies. Hours are in the viewer's time zone.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from app.foundation.common_service.clock import now_ms
from app.foundation.common_service.mathstats import mean, percentile
from app.foundation.database_service.repositories.den import DenRepository
from app.mind.memory_service.service import MemoryManager, MemoryServiceError

__all__ = ["GAP_MS", "board", "build", "conversations", "favourite", "memory_count", "pack"]

GAP_MS = 30 * 60_000
_NOT_FAVOURITE = frozenset({"wary", "dangerous"})
_LEVEL_NAMES = ("trusted", "friend", "acquaintance", "stranger", "wary", "dangerous")
_HOUR = 3_600_000
_EMOJI = re.compile(
    "[\U0001f300-\U0001faff\U00002600-\U000027bf\U0001f000-\U0001f2ff\U0001f900-\U0001f9ff]"
)


def conversations(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """``[{chat_id, messages, people}]``: runs of messages with no 30-minute gap."""
    found: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    last_chat, last_at = None, 0
    for m in messages:
        if current is None or m["chat_id"] != last_chat or m["sent_at"] - last_at > GAP_MS:
            current = {"chat_id": m["chat_id"], "messages": 0, "people": set()}
            found.append(current)
        current["messages"] += 1
        if m["direction"] == "in" and m["sender_user_id"]:
            current["people"].add(m["sender_user_id"])
        last_chat, last_at = m["chat_id"], m["sent_at"]
    return [{**c, "people": len(c["people"])} for c in found]


def memory_count(memory: MemoryManager) -> int | None:
    """Live memories, or ``None`` when the memory store is not available."""
    try:
        return len(memory.live())
    except MemoryServiceError:
        return None


def _plate(person: dict[str, Any] | None) -> dict[str, Any] | None:
    if person is None:
        return None
    keys = ("user_id", "name", "username", "trust", "level", "feeling", "opinion", "interactions")
    return {k: person[k] for k in keys}


def favourite(people: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Highest feeling, ties to whoever talks to him most. Never someone wary or dangerous."""
    liked = [p for p in people if p["feeling"] > 0 and p["level"] not in _NOT_FAVOURITE]
    return max(liked, key=lambda p: (p["feeling"], p["interactions"]), default=None)


def pack(people: list[dict[str, Any]]) -> dict[str, Any]:
    by_trust = sorted(people, key=lambda p: (p["trust"], p["interactions"]))
    return {
        "people": len(people),
        "mean_trust": round(mean(p["trust"] for p in people), 1) if people else None,
        "highest": _plate(by_trust[-1]) if people else None,
        "lowest": _plate(by_trust[0]) if len(people) > 1 else None,
        "favourite": _plate(favourite(people)),
    }


def _hours(messages: list[dict[str, Any]], offset_ms: int) -> Counter[int]:
    return Counter(
        ((m["sent_at"] + offset_ms) // _HOUR) % 24 for m in messages if m["direction"] == "in"
    )


def _day_start(now: int, offset_ms: int) -> int:
    local = now + offset_ms
    return local - local % (24 * _HOUR) - offset_ms


async def board(
    repo: DenRepository, people: list[dict[str, Any]], hours: Counter[int], offset_ms: int
) -> dict[str, Any]:
    """The live board: today, the last thing he said, hours, talkers, levels, latest diary."""
    now = now_ms()
    levels = Counter(p["level"] for p in people)
    last = await repo.last_said()
    return {
        "today": await repo.today(_day_start(now, offset_ms)),
        "last_said": {**last, "text": last["text"][:220]} if last else None,
        "hours": [hours.get(h, 0) for h in range(24)],
        "talkers_week": await repo.talkers_since(now - 7 * 24 * _HOUR),
        "levels": {name: levels.get(name, 0) for name in _LEVEL_NAMES},
        "latest_diary": await repo.latest_diary(),
    }


async def build(repo: DenRepository, tz_offset_min: int, memories: int | None) -> dict[str, Any]:
    messages = await repo.messages()
    talks = conversations(messages)
    chats = await repo.chats()
    offset_ms = tz_offset_min * 60_000
    hours = _hours(messages, offset_ms)
    people = await repo.people()
    inbound = sum(hours.values())
    texts = await repo.bot_texts()
    emoji = Counter(e for text in texts for e in _EMOJI.findall(text))
    replies = await repo.reply_times()
    return {
        "chats": {
            "total": sum(chats.values()),
            "groups": chats.get("group", 0) + chats.get("supergroup", 0),
            "private": chats.get("private", 0),
        },  # fmt: skip
        "conversations": {
            "count": len(talks),
            "mean_messages": round(mean(c["messages"] for c in talks), 1) if talks else None,
            "longest": max((c["messages"] for c in talks), default=0),
        },
        "pack": pack(people),
        "board": await board(repo, people, hours, offset_ms),
        "facts": {
            **await repo.totals(),
            "words_written": sum(len(t.split()) for t in texts),
            "busiest_hour": hours.most_common(1)[0][0] if hours else None,
            "night_share": round(sum(hours[h] for h in range(6)) / inbound, 3) if inbound else None,
            "chattiest": await repo.chattiest(),
            "top_tool": await repo.top_tool(),
            "top_emoji": dict(zip(("emoji", "count"), emoji.most_common(1)[0], strict=True))
            if emoji
            else None,
            "median_reply_ms": percentile(replies, 50),
            "memories": memories,
        },
    }
