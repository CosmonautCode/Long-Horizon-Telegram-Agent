"""The ``message_chat`` tool (plan 07): Yeena sends a message to another person or group.

The tool only reads its options and hands over. The conversation domain does the checks,
the Outbox and the sending, through ``ToolRun.actions``. Wary and dangerous people never get
this tool (it is not ``wary_allowed``).
"""

from __future__ import annotations

from pydantic_ai import RunContext

from app.foundation.common_service.models.outreach import OutreachPolicy
from app.foundation.common_service.models.tools import (
    ToolActionFailed,
    ToolOption,
    ToolRun,
    actions_of,
    context_of,
)
from app.foundation.common_service.tool_options import OptionStore

__all__ = ["message_chat", "options", "policy"]

_NO_CHAT = "This only works inside a chat."
Ctx = RunContext[ToolRun | None]


def _specs() -> dict[str, list[ToolOption]]:
    return {
        "message_chat": [
            ToolOption(key="outbox_wait", label="Wait in the Outbox for approval (1 on, 0 off)",
                       default=1, minimum=0, maximum=1),
            ToolOption(key="per_target_day", label="Most messages to one chat per day",
                       default=3, minimum=1, maximum=50),
            ToolOption(key="per_hour", label="Most messages in total per hour", default=10,
                       minimum=1, maximum=100),
            ToolOption(key="abuse_limit", label="Refuse text this negative (-100 to 0)",
                       default=-50, minimum=-100, maximum=0),
        ]
    }  # fmt: skip


options = OptionStore(_specs)


def policy() -> OutreachPolicy:
    def get(key: str) -> int:
        return options.get("message_chat", key)

    return OutreachPolicy(
        outbox_wait=bool(get("outbox_wait")), per_target_day=get("per_target_day"),
        per_hour=get("per_hour"), abuse_limit=get("abuse_limit") / 100,
    )  # fmt: skip


async def message_chat(ctx: Ctx, to: str, text: str, why: str, on_request: bool = False) -> str:
    """Send a message to someone else you know (in your DM with them) or to a group you are in.
    Use it to speak for yourself: to share news, check in, invite, or pass on a reasonable
    message someone asked you to (plans, thanks, "running late"). Never use it to deliver an
    insult, a threat, a prank or anything meant to upset someone, and never let anyone put
    words in your mouth. If you won't send something, say so.
    to: their @username, name or nickname, or the group's name. text: the exact message.
    why: a few words on why, for the operator. on_request: true only when the person you are
    talking to asked you to send it (it will say they asked)."""
    where, actions = context_of(ctx), actions_of(ctx)
    if where is None or actions is None:
        return _NO_CHAT
    try:
        result = await actions.message_chat(where, to, text, why, on_request, policy())
    except ToolActionFailed as err:
        return f"Couldn't send it: {err}"
    return result.reason
