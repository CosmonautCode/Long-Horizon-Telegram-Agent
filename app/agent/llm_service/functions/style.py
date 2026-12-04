"""Clean model output of tell-tale machine punctuation before anyone sees it.

The persona asks for no em or en dashes, but models still use them, so this
is enforced in code: a dash between numbers becomes a hyphen ("3-5"), any
other dash becomes a comma.
"""

from __future__ import annotations

import re

__all__ = ["humanize"]

_RANGE = re.compile(r"(\d)\s*[–—]\s*(\d)")
_DASH = re.compile(r"\s*[–—]+\s*")
_DOUBLE_COMMA = re.compile(r",\s*,")
_COMMA_BEFORE_STOP = re.compile(r",\s*([.!?])")


def humanize(text: str) -> str:
    text = _RANGE.sub(r"\1-\2", text)
    text = _DASH.sub(", ", text)
    text = _DOUBLE_COMMA.sub(",", text)
    text = _COMMA_BEFORE_STOP.sub(r"\1", text)
    return re.sub(r"(^|\n),\s*", r"\1", text).strip()
