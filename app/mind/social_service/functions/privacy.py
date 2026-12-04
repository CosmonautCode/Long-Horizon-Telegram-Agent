"""The private-DM rule (plan 05): use what you know, never retell what was said in private.

A person with ``private_dms`` on keeps their DM private: facts from it are shown in other chats
without a source, their DM's diary stays in that DM, and generated text that copies six or more
words in a row from their DM messages is dropped.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

__all__ = ["COPY_WORDS", "copied", "hidden_elsewhere"]

COPY_WORDS = 6
_WORD = re.compile(r"[\w']+")


def hidden_elsewhere(dm_chat_id: int | None, private_people: set[int], chat_id: int) -> bool:
    """True when something from the DM ``dm_chat_id`` must not be shown in ``chat_id``.

    In Telegram a private chat's id is the other person's user id.
    """
    return dm_chat_id is not None and dm_chat_id in private_people and dm_chat_id != chat_id


def _shingles(text: str) -> set[tuple[str, ...]]:
    words = [w.casefold() for w in _WORD.findall(text)]
    return {tuple(words[i : i + COPY_WORDS]) for i in range(len(words) - COPY_WORDS + 1)}


def copied(text: str, sources: Iterable[str]) -> bool:
    """True when ``text`` repeats ``COPY_WORDS`` or more words in a row from any source."""
    mine = _shingles(text)
    if not mine:
        return False
    return any(mine & _shingles(source) for source in sources)
