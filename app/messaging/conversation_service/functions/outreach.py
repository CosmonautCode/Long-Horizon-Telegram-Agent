"""Messaging another chat (plan 07): find the target, run the checks, then queue or send.

Every message waits in the Outbox unless the global wait is off or the target chat is set to
"send straight away". A request ("tell Sam I'm late") is only accepted as one when the asker's
message names the target, and the code adds who asked, so nobody can put words in Yeena's
mouth. Hostile text is refused whoever wrote it.
"""

from __future__ import annotations

import re
from typing import Any

from app.foundation.common_service.clock import now_ms
from app.foundation.common_service.models.outreach import OutreachPolicy, OutreachResult
from app.foundation.common_service.models.tools import ToolContext
from app.foundation.database_service.models import ChatRecord
from app.foundation.database_service.repositories import ChatFilter
from app.messaging.conversation_service.functions import outbox as conversation_outbox
from app.messaging.conversation_service.models.deps import ReplyDeps

__all__ = ["MAX_CHARS", "REQUEST_WINDOW_MS", "Target", "names_target", "send_or_queue"]

MAX_CHARS = 1000
REQUEST_WINDOW_MS = 10 * 60_000
_REQUEST_MESSAGES = 5  # the asker's last few messages in this chat
_DAY = 86_400_000
_HOUR = 3_600_000
_GROUPS = ("group", "supergroup")
_UNREACHABLE = (
    "You can only message people who have DM'd you before, or groups you are in. {to!r} is neither."
)


class Target:
    """The chat to message, and the person when it is a DM."""

    def __init__(self, chat: ChatRecord, person: dict[str, Any] | None, aliases: list[str]):
        self.chat = chat
        self.person = person
        self.aliases = aliases

    @property
    def label(self) -> str:
        if self.person is not None:
            return self.person["first_name"] or self.person["username"] or str(self.chat.id)
        return self.chat.title or str(self.chat.id)


def _refused(reason: str) -> OutreachResult:
    return OutreachResult(status="refused", reason=reason)


async def _find_group(deps: ReplyDeps, name: str) -> ChatRecord | None:
    chats = await deps.chats.list(limit=50, filters=ChatFilter(q=name, archived=None))
    groups = [c for c in chats if c.type in _GROUPS]
    exact = [c for c in groups if (c.title or "").casefold() == name.casefold()]
    found = exact or groups
    return found[0] if len(found) == 1 else None


async def _resolve(deps: ReplyDeps, to: str) -> Target | None:
    name = " ".join(to.split()).lstrip("@")
    if not name:
        return None
    person = await deps.people.find_known(name)
    if person is not None:
        chat = await deps.chats.get(person["id"])  # a DM's chat id is the person's user id
        if chat is not None and chat.type == "private":
            return Target(chat, person, await deps.social.aliases(person["id"]))
    group = await _find_group(deps, name)
    return Target(group, None, []) if group is not None else None


def names_target(text: str, target: Target) -> bool:
    """True when ``text`` names the target by @username, name, nickname or group title."""
    names = [target.chat.title, *target.aliases]
    if target.person is not None:
        p = target.person
        full = " ".join(n for n in (p["first_name"], p["last_name"]) if n)
        names += [p["username"], p["first_name"], full]
    lowered = text.casefold()
    for name in {n.strip().casefold() for n in names if n and n.strip()}:
        if re.search(rf"(?<![\w]){re.escape(name)}(?![\w])", lowered):
            return True
    return False


async def _blocked_reason(deps: ReplyDeps, target: Target) -> str | None:
    chat = target.chat
    if chat.left_at is not None or chat.mode == "stopped":
        return f"You're not in {target.label} any more."
    if chat.mode == "manual":
        return f"The operator is handling {target.label} by hand right now. Leave it."
    if target.person is None:
        return None
    user = await deps.users.get(target.person["id"])
    rel = await deps.relationships.get(target.person["id"])
    if user is not None and user.access == "blocked":
        return f"{target.label} is blocked. You don't message them."
    if rel is not None and rel.level == "dangerous":
        return f"You don't message {target.label}: you see them as dangerous."
    if user is not None and user.no_outreach:
        return f"{target.label} doesn't want you to message them first."
    return None


async def _over_limit(deps: ReplyDeps, target: Target, policy: OutreachPolicy) -> str | None:
    now = now_ms()
    if await deps.outbox.count_since(now - _DAY, target.chat.id) >= policy.per_target_day:
        return f"You've already messaged {target.label} enough today."
    if await deps.outbox.count_since(now - _HOUR) >= policy.per_hour:
        return "You've sent a lot of messages to other chats this hour. Wait a while."
    return None


async def _asked_for(deps: ReplyDeps, where: ToolContext, trigger: str, target: Target) -> bool:
    """A request counts when the asker named the target in this message or in one of their
    messages in this chat in the last ``REQUEST_WINDOW_MS`` ("tell Moba something", then the
    words in the next message)."""
    if names_target(trigger, target):
        return True
    if where.sender_user_id is None:
        return False
    recent = await deps.people.recent_messages(where.chat_id, now_ms() - REQUEST_WINDOW_MS, 20)
    mine = [m["text"] for m in recent if m["sender_user_id"] == where.sender_user_id]
    return any(names_target(text, target) for text in mine[-_REQUEST_MESSAGES:])


async def _leaks_private_dm(deps: ReplyDeps, where: ToolContext, text: str) -> bool:
    """Initiative messages must not quote a DM whose person keeps their DMs private."""
    if where.chat_type != "private" or where.sender_user_id is None:
        return False
    rel = await deps.relationships.get(where.sender_user_id)
    if rel is None or not rel.private_dms:
        return False
    recent = await deps.people.recent_messages(where.chat_id, now_ms() - 7 * _DAY, 200)
    return deps.social.copies(text, [m["text"] for m in recent if m["direction"] == "in"])


async def send_or_queue(
    deps: ReplyDeps,
    where: ToolContext,
    trigger_text: str,
    to: str,
    text: str,
    why: str,
    on_request: bool,
    policy: OutreachPolicy,
    turn_id: int | None,
) -> OutreachResult:
    text = text.strip()
    if not text or len(text) > MAX_CHARS:
        return _refused(f"The message needs 1 to {MAX_CHARS} characters.")
    target = await _resolve(deps, to)
    if target is None:
        return _refused(_UNREACHABLE.format(to=to))
    if target.chat.id == where.chat_id:
        return _refused("That's the chat you're in. Just reply here.")
    reason = await _blocked_reason(deps, target) or await _over_limit(deps, target, policy)
    if reason:
        return _refused(reason)
    asked = on_request and await _asked_for(deps, where, trigger_text, target)
    score = await deps.relationships.score_text(text)
    if score is not None and score <= policy.abuse_limit:
        return _refused(
            "That reads as hostile. You only send friendly or useful messages. "
            "Say you won't pass it on."
        )
    if not asked and await _leaks_private_dm(deps, where, text):
        return _refused("That repeats what was said in a private DM. Say it in your own words.")
    if asked:
        text = f'{where.sender_name or "Someone"} asked me to pass this on: "{text}"'
    wait = policy.outbox_wait and not target.chat.outreach_direct
    item = await deps.outbox.add(
        source_chat_id=where.chat_id, source_user_id=where.sender_user_id,
        target_chat_id=target.chat.id, text=text, why=" ".join(why.split())[:200] or None,
        on_request=asked, status="pending", turn_id=turn_id,
    )  # fmt: skip
    await deps.audit.add("outreach.queued", target_type="chat", target_id=target.chat.id,
                         detail={"outbox_id": item["id"], "on_request": asked})  # fmt: skip
    if wait:
        conversation_outbox.announce(deps, item["id"])
        return OutreachResult(
            status="queued", outbox_id=item["id"],
            reason=f"Queued for the operator to approve before it goes to {target.label}. "
            "Don't say it was sent.",
        )  # fmt: skip
    sent = await conversation_outbox.deliver(deps, item["id"])
    if sent["status"] != "sent":
        return _refused(f"Telegram didn't take it: {sent.get('error') or 'unknown error'}.")
    return OutreachResult(status="sent", outbox_id=item["id"], reason=f"Sent to {target.label}.")
