"""Transport-free view of one inbound Telegram message."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

__all__ = ["InboundMessage", "Sender", "StickerInfo"]


class Sender(BaseModel):
    """The Telegram user who sent a message."""

    model_config = ConfigDict(frozen=True)

    id: int
    username: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    language_code: str | None = None
    is_bot: bool = False

    @property
    def display_name(self) -> str | None:
        name = " ".join(part for part in (self.first_name, self.last_name) if part)
        return name or None


class StickerInfo(BaseModel):
    """A sticker someone sent. ``file_id`` is what the bot needs to send it again."""

    model_config = ConfigDict(frozen=True)

    file_id: str
    file_unique_id: str
    emoji: str | None = None
    set_name: str | None = None


class InboundMessage(BaseModel):
    """Facts about one message. Deciding whether to answer is the conversation's job.

    ``kind``: ``text``, ``sticker``, or a synthetic event: ``joined`` (someone joined a group),
    ``button`` (someone tapped a button under Yeena's message) or ``follow_up`` (a follow-up
    Yeena planned). Synthetic events have no Telegram ids and are ``addressed`` to the bot.
    """

    model_config = ConfigDict(frozen=True)

    update_id: int | None
    chat_id: int
    chat_type: str
    chat_title: str | None = None
    chat_username: str | None = None
    message_id: int | None
    sent_at: int
    text: str
    model_text: str
    sender: Sender | None = None
    reply_to_message_id: int | None = None
    mentions_bot: bool = False
    replies_to_bot: bool = False
    kind: str = "text"
    addressed: bool = False
    sticker: StickerInfo | None = None
