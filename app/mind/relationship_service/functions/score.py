"""The numbers of a relationship: levels, feeling, moving average, caps and decay. Pure functions.

The model only proposes changes. Every limit on them lives here, in code.

- trust 0..100 sets the level (six levels, with a margin so levels do not flicker)
- feeling -100..100 is what Yeena feels about the person (dislike to affection)
- sentiment -1..1 is their mood toward Yeena, from the local sentiment model
"""

from __future__ import annotations

__all__ = [
    "BLOCK_LEVEL",
    "LEVELS",
    "NEW_TRUST",
    "allowed_delta",
    "allowed_feeling",
    "decay_step",
    "feeling_word",
    "level_for",
    "level_rank",
    "mood_nudge",
    "moved_sentiment",
    "sentiment_word",
    "trend_word",
]

# (name, lowest trust) from the bottom up.
LEVELS: tuple[tuple[str, int], ...] = (
    ("dangerous", 0),
    ("wary", 10),
    ("stranger", 25),
    ("acquaintance", 40),
    ("friend", 60),
    ("trusted", 80),
)
BLOCK_LEVEL = "dangerous"  # moving into this level blocks the person
NEW_TRUST = 30
MARGIN = 3  # a level changes only this far past its boundary, so it does not flicker
ALPHA = 0.15  # weight of one new message in the sentiment average
REVIEW_UP, REVIEW_DOWN = 5, -10
DAY_UP, DAY_DOWN = 8, -20
FEELING_REVIEW, FEELING_DAY = 10, 25
DECAY_TARGET = 35

_RANK = {name: i for i, (name, _low) in enumerate(LEVELS)}
_ALIASES = {"pack": "trusted"}  # plan 04 name


def level_rank(level: str) -> int:
    return _RANK.get(_ALIASES.get(level, level), _RANK["stranger"])


def _raw_level(trust: int) -> str:
    return next(name for name, low in reversed(LEVELS) if trust >= low)


def level_for(trust: int, current: str | None = None) -> str:
    """The level for ``trust``, keeping ``current`` until trust is ``MARGIN`` past a boundary."""
    trust = max(0, min(100, trust))
    raw = _raw_level(trust)
    current = _ALIASES.get(current, current) if current else current
    if current not in _RANK:
        return raw
    if _RANK[raw] > _RANK[current]:
        up = _raw_level(max(0, trust - MARGIN))
        return up if _RANK[up] > _RANK[current] else current
    if _RANK[raw] < _RANK[current]:
        down = _raw_level(min(100, trust + MARGIN))
        return down if _RANK[down] < _RANK[current] else current
    return current


def moved_sentiment(old: float, new: float, alpha: float = ALPHA) -> float:
    """Moving average: one message moves it a little, a lasting mood a lot."""
    return round(max(-1.0, min(1.0, (1 - alpha) * old + alpha * new)), 4)


def _capped(proposed: int, today: int, per_review: tuple[int, int], per_day: tuple[int, int]):
    low, high = per_review
    day_low, day_high = per_day
    delta = max(low, min(high, proposed))
    if delta > 0:
        return max(0, min(delta, day_high - max(0, today)))
    return min(0, max(delta, day_low - min(0, today)))


def allowed_delta(proposed: int, changed_today: int) -> int:
    """Clamp a proposed trust change to the per-review and per-day caps."""
    return _capped(proposed, changed_today, (REVIEW_DOWN, REVIEW_UP), (DAY_DOWN, DAY_UP))


def allowed_feeling(proposed: int, changed_today: int) -> int:
    """Clamp a proposed feeling change: ±10 per review, ±25 per day."""
    return _capped(
        proposed, changed_today, (-FEELING_REVIEW, FEELING_REVIEW), (-FEELING_DAY, FEELING_DAY)
    )


def mood_nudge(sentiment: float) -> int:
    """A small pull on feeling from their recent mood, applied every 10 messages."""
    return round(sentiment * 2)


def decay_step(trust: int) -> int:
    """One step toward ``DECAY_TARGET``: old friends fade, wary people get a fresh start."""
    if trust > DECAY_TARGET:
        return trust - 1
    if trust < DECAY_TARGET:
        return trust + 1
    return trust


def feeling_word(feeling: int) -> str:
    if feeling >= 60:
        return "you really like them"
    if feeling >= 20:
        return "you like them"
    if feeling > -20:
        return "you're neutral about them"
    if feeling > -60:
        return "you don't like them much"
    return "you can't stand them"


def sentiment_word(sentiment: float) -> str:
    if sentiment >= 0.3:
        return "warm"
    if sentiment >= 0.1:
        return "mostly friendly"
    if sentiment <= -0.3:
        return "unhappy with you lately"
    if sentiment <= -0.1:
        return "a bit cool lately"
    return "neutral"


def trend_word(trust_changes: list[int]) -> str:
    """From the most recent trust changes, newest last."""
    total = sum(trust_changes[-3:])
    if total >= 3:
        return "warming up"
    if total <= -3:
        return "cooling off"
    return "steady"
