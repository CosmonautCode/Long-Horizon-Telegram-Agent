"""Telegram events that are not messages: reactions on Yeena's messages and button taps."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from app.messaging.telegram_service.models.inbound import Sender

__all__ = ["ButtonTap", "ReactionEvent"]


class ReactionEvent(BaseModel):
    """Someone changed their reaction on a message. ``added``/``removed``: emoji."""

    model_config = ConfigDict(frozen=True)

    chat_id: int
    tg_message_id: int
    user: Sender | None = None
    added: tuple[str, ...] = ()
    removed: tuple[str, ...] = ()


class ButtonTap(BaseModel):
    """Someone tapped a button Yeena sent. ``data`` is ``b:<prompt id>:<choice index>``."""

    model_config = ConfigDict(frozen=True)

    callback_id: str
    chat_id: int
    chat_type: str
    chat_title: str | None = None
    tg_message_id: int | None = None
    data: str
    user: Sender
