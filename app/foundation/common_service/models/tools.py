"""Tool schemas: option specs, stored tool settings and the console's tool view."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict, Field

__all__ = [
    "ToolActionFailed",
    "ToolActions",
    "ToolContext",
    "ToolRun",
    "ToolSpec",
    "ToolOption",
    "ToolOptionView",
    "ToolSettings",
    "ToolUpdate",
    "ToolView",
    "ToolsConfig",
    "ToolsOverview",
    "ToolsSwitch",
    "actions_of",
    "context_of",
]


class ToolOption(BaseModel):
    """One whole-number setting that a tool reads at call time."""

    model_config = ConfigDict(frozen=True)

    key: str
    label: str
    default: int
    minimum: int
    maximum: int
    help: str = ""


@dataclass(frozen=True)
class ToolSpec:
    """A tool as its owning domain offers it. ``func`` may take a ``RunContext[ToolRun]``."""

    func: Callable[..., Any]
    group: str
    default_enabled: bool = True
    wary_allowed: bool = True  # offered to people at the "wary" level (default; settable)
    options: tuple[ToolOption, ...] = field(default_factory=tuple)

    @property
    def name(self) -> str:
        return self.func.__name__


class ToolContext(BaseModel):
    """Who and where a reply is for. Tools read the chat from here, never from arguments."""

    model_config = ConfigDict(frozen=True)

    chat_id: int
    chat_type: str
    chat_title: str | None = None
    sender_user_id: int | None = None
    sender_name: str | None = None
    tg_message_id: int | None = None
    trust: int | None = None
    level: str | None = None  # relationship level; None when the person is not tracked
    now: int = 0


class ToolActionFailed(Exception):
    """A Telegram action a tool asked for did not happen. The tool tells the model why."""


class ToolActions(Protocol):
    """Telegram actions the conversation domain performs for a tool."""

    async def react(self, chat_id: int, tg_message_id: int, emoji: str) -> None: ...

    async def remind(self, chat_id: int, text: str, send_at: int) -> int: ...

    async def pending_reminders(self, chat_id: int) -> int: ...

    async def poll(
        self, chat_id: int, question: str, options: list[str], correct: int | None = None
    ) -> None: ...

    async def follow_up(self, chat_id: int, note: str, at: int) -> int: ...

    async def sticker_menu(self) -> list[str]: ...

    async def sticker(self, chat_id: int, pick: str) -> str | None: ...

    async def dice(self, chat_id: int, emoji: str) -> int: ...

    async def buttons(self, chat_id: int, question: str, choices: list[str]) -> None: ...

    async def pin(self, chat_id: int, text: str) -> None: ...

    async def message_chat(
        self, where: ToolContext, to: str, text: str, why: str, on_request: bool, policy: Any
    ) -> Any: ...  # policy: OutreachPolicy, returns OutreachResult (models.outreach)


@dataclass(frozen=True)
class ToolRun:
    """The run deps every tool receives. ``None`` deps: a playground or insight run."""

    context: ToolContext
    actions: Any = None  # a ToolActions; typed Any because a Protocol cannot be validated


def context_of(ctx: Any) -> ToolContext | None:
    """The reply's context from a pydantic-ai ``RunContext``, or ``None`` outside a reply."""
    deps = getattr(ctx, "deps", None)
    return deps.context if isinstance(deps, ToolRun) else None


def actions_of(ctx: Any) -> ToolActions | None:
    """The Telegram actions of the reply's chat, or ``None`` outside a reply."""
    deps = getattr(ctx, "deps", None)
    return deps.actions if isinstance(deps, ToolRun) else None


class ToolSettings(BaseModel):
    """Stored settings of one tool. ``description`` replaces the docstring the model sees."""

    model_config = ConfigDict(frozen=True)

    enabled: bool | None = None  # None: the tool's own default
    wary: bool | None = None  # offered to wary people; None: the tool's own default
    description: str | None = Field(default=None, max_length=2000)
    options: dict[str, int] = Field(default_factory=dict)


class ToolsConfig(BaseModel):
    """All tool settings, stored as one JSON value. ``enabled`` is the master switch."""

    model_config = ConfigDict(frozen=True)

    enabled: bool = True
    tools: dict[str, ToolSettings] = Field(default_factory=dict)


class ToolOptionView(ToolOption):
    value: int


class ToolView(BaseModel):
    """What the console shows for one tool: the exact definition the model receives."""

    name: str
    group: str
    enabled: bool
    default_description: str
    description: str
    custom_description: bool
    wary_allowed: bool = True
    parameters: dict[str, Any]
    options: list[ToolOptionView]
    calls: int = 0
    retries: int = 0
    no_result: int = 0
    chats: int = 0
    last_called_at: int | None = None


class ToolsOverview(BaseModel):
    """Every tool with its use over the last ``days`` days, and how often replies used tools."""

    enabled: bool
    days: int
    replies: int
    replies_with_tools: int
    series: dict[str, list[int]]
    tools: list[ToolView]


class ToolUpdate(BaseModel):
    """A partial change. An empty ``description`` restores the default text."""

    enabled: bool | None = None
    wary: bool | None = None
    description: str | None = Field(default=None, max_length=2000)
    options: dict[str, int] | None = None


class ToolsSwitch(BaseModel):
    enabled: bool
