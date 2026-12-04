"""Background memory work: the diary (nightly and during the day), self-care, auto-saved
memories, and "Write diary now".

Module-level state: the time zone, the loop task, the day the nightly diary last ran, and a
"self-care wanted" flag the prompt builder sets when layer 7 is over its threshold.
Every model call is low priority: skipped while replies use every slot or during a 429
back-off, and tried again at the next wake (every 10 minutes).
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import suppress
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.agent.llm_service.service import LlmError
from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.errors import DatabaseError
from app.mind.social_service.functions import autosave as social_autosave
from app.mind.social_service.functions import diary as social_diary
from app.mind.social_service.functions import selfcare as social_selfcare
from app.mind.social_service.functions import settings as social_settings
from app.mind.social_service.models.deps import SocialDeps

__all__ = [
    "configure",
    "day_bounds",
    "daytime",
    "local_day",
    "model_free",
    "nightly",
    "request_selfcare",
    "reset",
    "selfcare_if_wanted",
    "start",
    "stop",
    "tick",
    "write_now",
]

logger = logging.getLogger(__name__)
WAKE_SECONDS = 600
_HOUR = 3_600_000
_DAYTIME_PER_WAKE = 3
_QUIET_ENOUGH = 5  # people's messages a slower chat needs before a daytime entry
_PRIVATE_WINDOW = 30 * 86_400_000
_zone = ZoneInfo("UTC")
_task: asyncio.Task | None = None
_nightly_done: str | None = None
_selfcare_wanted = False


def configure(timezone: str) -> None:
    global _zone
    try:
        _zone = ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError):
        logger.warning("Unknown time zone %r; the diary uses UTC", timezone)
        _zone = ZoneInfo("UTC")


def reset() -> None:
    global _nightly_done, _selfcare_wanted, _zone
    _nightly_done, _selfcare_wanted, _zone = None, False, ZoneInfo("UTC")


def request_selfcare() -> None:
    global _selfcare_wanted
    _selfcare_wanted = True


def local_day(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=_zone).strftime("%Y-%m-%d")


def day_bounds(day: str) -> tuple[int, int]:
    start = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=_zone)
    end = start + timedelta(days=1)
    return int(start.timestamp() * 1000), int(end.timestamp() * 1000)


def model_free(deps: SocialDeps) -> bool:
    if deps.llm is None:
        return False
    usage = deps.llm.limiter_usage()
    return usage["in_use"] < usage["capacity"] and not usage.get("cooldown_s")


async def _write_day(
    deps: SocialDeps, day: str, until: int, author: str, chat_id: int | None
) -> tuple[int, bool]:
    """``(entries written, finished)``. Not finished when the model was busy. The nightly
    entry only covers what the day's daytime and manual entries did not."""
    day_start, _end = day_bounds(day)
    written = 0
    for chat in await deps.diary.active_chats(day_start, until):
        if chat_id is not None and chat["chat_id"] != chat_id:
            continue
        if author == "nightly" and await deps.diary.has_entry(chat["chat_id"], day, author):
            continue
        since = day_start
        covered = await deps.diary.covered_until(chat["chat_id"], day)
        if author == "nightly" and covered is not None:
            since = max(day_start, covered + 1)
            if len(await deps.diary.messages(chat["chat_id"], since, until, 5)) < 3:
                continue  # the daytime entries already tell the day
        if not model_free(deps):
            return written, False
        if await _write_one(deps, chat, day, author, since, until):
            written += 1
    return written, True


async def _write_one(
    deps: SocialDeps, chat: dict, day: str, author: str, since: int, until: int
) -> bool:
    text = await social_diary.summarise_chat(
        deps, chat["chat_id"], chat["title"] or "a chat", since, until
    )
    if not text:
        return False
    return bool(await social_diary.add(deps, chat["chat_id"], day, author, text, until - 1))


async def daytime(deps: SocialDeps) -> int:
    """Diary entries during the day: for each chat with enough new messages since its last
    entry today (or a quieter chat after some hours). At most ``_DAYTIME_PER_WAKE`` per wake."""
    settings = await social_settings.load(deps.settings)
    if not settings.daytime_diary:
        return 0
    now = now_ms()
    day = local_day(now)
    day_start, _end = day_bounds(day)
    written = 0
    for chat in await deps.diary.activity(day_start, now + 1):
        if written >= _DAYTIME_PER_WAKE or not model_free(deps):
            break
        since = max(day_start, (await deps.diary.covered_until(chat["chat_id"], day) or 0) + 1)
        new = await deps.diary.messages(chat["chat_id"], since, now + 1, 1000)
        people = sum(1 for m in new if m["direction"] == "in")
        waited = now - since >= settings.diary_every_hours * _HOUR
        if len(new) >= settings.diary_every_messages or (waited and people >= _QUIET_ENOUGH):
            if await _write_one(deps, chat, day, "daytime", since, new[-1]["sent_at"] + 1):
                written += 1
    return written


async def nightly(deps: SocialDeps) -> tuple[int, bool]:
    """Yesterday's diary entry for every chat that was active, once per chat."""
    yesterday = local_day(now_ms() - 86_400_000)
    return await _write_day(deps, yesterday, day_bounds(yesterday)[1], "nightly", None)


async def write_now(deps: SocialDeps, chat_id: int | None) -> int:
    """Today's entry so far, for one chat or every chat active today (the console button)."""
    written, _finished = await _write_day(
        deps, local_day(now_ms()), now_ms() + 1, "manual", chat_id
    )
    return written


async def selfcare_if_wanted(deps: SocialDeps, *, force: bool = False) -> int:
    global _selfcare_wanted
    if not (force or _selfcare_wanted) or not model_free(deps):
        return 0
    known = await deps.known.known()
    since = now_ms() - _PRIVATE_WINDOW
    texts: list[str] = []
    for person in (p for p in known if p["private_dms"]):
        rows = await deps.diary.messages(person["user_id"], since, now_ms() + 1, 500)
        texts.extend(row["text"] for row in rows)
    written = await social_selfcare.run(deps, texts)
    _selfcare_wanted = False
    return written


async def tick(deps: SocialDeps) -> None:
    """One wake: the nightly diary after ``nightly_hour``, then self-care if wanted."""
    global _nightly_done
    settings = await social_settings.load(deps.settings)
    today = local_day(now_ms())
    hour = datetime.now(tz=_zone).hour
    if _nightly_done != today and hour >= settings.nightly_hour and model_free(deps):
        _written, finished = await nightly(deps)
        if finished:
            await selfcare_if_wanted(deps, force=True)
            _nightly_done = today
    else:
        await selfcare_if_wanted(deps)
    await daytime(deps)
    await social_autosave.run(deps)


async def _loop(deps: SocialDeps) -> None:
    while True:
        try:
            await tick(deps)
        except (LlmError, DatabaseError) as err:
            logger.warning("Memory background work failed: %s", err)
        await asyncio.sleep(WAKE_SECONDS)


def start(deps: SocialDeps) -> None:
    global _task
    if _task is None:
        _task = asyncio.create_task(_loop(deps))


async def stop() -> None:
    global _task
    task, _task = _task, None
    if task is not None:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
