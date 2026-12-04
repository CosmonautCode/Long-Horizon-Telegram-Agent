"""What the den shows: the safe part of the Overview, and the viewer's own card.

Safe means no other person's name and no message or diary text: counts, the hour chart,
people per level, fun facts. The shared part is cached for ``CACHE_MS`` per time zone.
Module-level state: that cache.
"""

from __future__ import annotations

from typing import Any

from app.foundation.common_service.clock import now_ms

__all__ = ["CACHE_MS", "SAFE_FACTS", "cached", "public_view", "reset", "viewer_card"]

CACHE_MS = 30_000
SAFE_FACTS = (
    "first_message_at", "messages_out", "words_written", "busiest_hour", "night_share",
    "top_tool", "top_emoji", "median_reply_ms", "memories", "diary_entries", "soul_entries",
)  # fmt: skip
_DAY = 86_400_000
_cache: dict[int, tuple[int, dict[str, Any]]] = {}


def reset() -> None:
    _cache.clear()


def cached(tz: int) -> dict[str, Any] | None:
    hit = _cache.get(tz)
    return hit[1] if hit and hit[0] > now_ms() else None


def public_view(den: dict[str, Any], tz: int) -> dict[str, Any]:
    """Project the Overview data onto the safe fields, and cache it."""
    board, facts = den["board"], den["facts"]
    view = {
        "bot": {k: den["bot"].get(k) for k in ("name", "username", "creator")},
        "chats": den["chats"],
        "conversations": den["conversations"],
        "pack": {
            "people": den["pack"]["people"],
            "mean_trust": den["pack"]["mean_trust"],
            "levels": board["levels"],
        },  # fmt: skip
        "today": {k: board["today"].get(k) for k in ("messages", "people", "mood", "scored")},
        "hours": board["hours"],
        "facts": {k: facts.get(k) for k in SAFE_FACTS},
    }
    _cache[tz] = (now_ms() + CACHE_MS, view)
    return view


def _feeling(feeling: int) -> str:
    if feeling >= 60:
        return "I adore you."
    if feeling >= 20:
        return "I'm fond of you."
    if feeling > -20:
        return "I'm still making up my mind about you."
    if feeling > -60:
        return "I'm a bit wary of you."
    return "I keep my distance from you."


_LEVEL = {
    "trusted": "part of my inner pack", "friend": "a friend of mine",
    "acquaintance": "someone I know", "stranger": "still fairly new to me",
    "wary": "someone I keep an eye on", "dangerous": "not welcome",
}  # fmt: skip


def viewer_card(name: str, first_seen_at: int | None, rel: Any, creator: bool) -> dict[str, Any]:
    """ "You and Yeena": in his own voice, never the numbers."""
    days = max(1, (now_ms() - first_seen_at) // _DAY) if first_seen_at else None
    return {
        "name": name,
        "creator": creator,
        "known_days": days,
        "messages": rel.interactions if rel else 0,
        "level": _LEVEL.get(rel.level, "someone I know") if rel else "new to me",
        "feeling": _feeling(rel.feeling) if rel else "We've only just met.",
    }
