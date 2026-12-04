"""The toolbox tools as specs: group, default on or off, and options."""

from __future__ import annotations

from collections.abc import Callable

from app.agent.toolbox_service.functions import actions as toolbox_actions
from app.agent.toolbox_service.functions import fun as toolbox_fun
from app.agent.toolbox_service.functions import lookups as toolbox_lookups
from app.agent.toolbox_service.functions import outreach_tool as toolbox_outreach
from app.agent.toolbox_service.functions import telegram_fun as toolbox_telegram
from app.agent.toolbox_service.functions import web as toolbox_web
from app.foundation.common_service.models.tools import ToolOption, ToolSpec

__all__ = ["tool_specs"]


def tool_specs() -> list[ToolSpec]:
    """Simple and lookup tools are on by default. Telegram actions that post or schedule are
    off until switched on. Wary people get the simple and lookup tools, dice and quotes."""
    stores: dict[str, dict[str, list[ToolOption]]] = {
        "web": toolbox_web.options.specs(),
        "actions": {**toolbox_actions.options.specs(), **toolbox_outreach.options.specs()},
    }

    def spec(
        func: Callable[..., object], group: str, *, enabled: bool = True, wary: bool | None = None
    ) -> ToolSpec:
        opts = stores.get(group, {}).get(func.__name__, [])
        return ToolSpec(
            func=func, group=group, default_enabled=enabled, options=tuple(opts),
            wary_allowed=(group != "actions") if wary is None else wary,
        )  # fmt: skip

    return [
        spec(toolbox_fun.current_time, "fun"),
        spec(toolbox_fun.roll_dice, "fun"),
        spec(toolbox_fun.flip_coin, "fun"),
        spec(toolbox_fun.pick_one, "fun"),
        spec(toolbox_fun.calculate, "fun"),
        spec(toolbox_web.weather, "web"),
        spec(toolbox_web.wikipedia, "web"),
        spec(toolbox_lookups.convert_currency, "web"),
        spec(toolbox_lookups.define, "web"),
        spec(toolbox_lookups.trivia_question, "web"),
        spec(toolbox_telegram.send_dice, "actions", wary=True),
        spec(toolbox_telegram.quote, "actions", wary=True),
        spec(toolbox_telegram.send_sticker, "actions"),
        spec(toolbox_actions.react, "actions", enabled=False),
        spec(toolbox_actions.remind, "actions", enabled=False),
        spec(toolbox_actions.make_poll, "actions", enabled=False),
        spec(toolbox_telegram.ask_with_buttons, "actions", enabled=False),
        spec(toolbox_telegram.pin, "actions", enabled=False),
        spec(toolbox_telegram.follow_up, "actions", enabled=False),
        spec(toolbox_outreach.message_chat, "actions"),  # on: the Outbox guards it
    ]
