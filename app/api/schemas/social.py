"""Request bodies for the social memory routes: composer, soul, diary, to-do, aliases."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

__all__ = [
    "AliasIn",
    "ComposeIn",
    "DiaryWriteIn",
    "MarkFalseIn",
    "PrivateDmsIn",
    "SoulDecisionIn",
    "SoulIn",
    "StickerEnabledIn",
    "StickerNoteIn",
    "StickerPackDescriptionIn",
    "StickerPackIn",
    "TodoIn",
    "TodoOrderIn",
    "TodoPatch",
    "UnarchiveIn",
]


class ComposeIn(BaseModel):
    """``user_id`` empty: compose for a person Yeena has never met."""

    chat_id: int
    user_id: int | None = None
    text: str = Field(default="", max_length=4000)


class SoulIn(BaseModel):
    text: str = Field(min_length=1, max_length=200)


class SoulDecisionIn(BaseModel):
    status: Literal["active", "rejected", "removed"]


class DiaryWriteIn(BaseModel):
    """``chat_id`` empty: every chat active today."""

    chat_id: int | None = None


class TodoIn(BaseModel):
    scope: Literal["global", "chat"]
    chat_id: int | None = None
    text: str = Field(min_length=1, max_length=300)


class TodoPatch(BaseModel):
    text: str | None = Field(default=None, max_length=300)
    status: Literal["open", "done"] | None = None


class TodoOrderIn(BaseModel):
    ids: list[int]


class AliasIn(BaseModel):
    alias: str = Field(min_length=1, max_length=40)


class MarkFalseIn(BaseModel):
    marked_false: bool


class UnarchiveIn(BaseModel):
    ids: list[int]


class StickerPackIn(BaseModel):
    """The pack's short name, or its t.me/addstickers/<name> link."""

    name: str = Field(min_length=1, max_length=200)
    enable: bool = True


class StickerEnabledIn(BaseModel):
    enabled: bool


class StickerNoteIn(BaseModel):
    """What one sticker shows, e.g. "hyena laughing". Empty clears it."""

    note: str = Field(default="", max_length=80)


class StickerPackDescriptionIn(BaseModel):
    """What a pack's stickers show, e.g. "hyena stickers of Yeena". Empty clears it."""

    description: str = Field(default="", max_length=120)


class PrivateDmsIn(BaseModel):
    enabled: bool
