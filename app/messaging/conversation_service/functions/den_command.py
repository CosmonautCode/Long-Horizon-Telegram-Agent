"""``/den``: anyone can ask for the button that opens Yeena's den (the Mini App, plan 10).

It answers without the model. In a DM the button opens the Mini App in place; in a group it is
a link to the Mini App's ``t.me`` address (when one is set), because Telegram allows Mini App
buttons only in private chats.
"""

from __future__ import annotations

from app.messaging.conversation_service.models.deps import ReplyDeps
from app.messaging.telegram_service.models.inbound import InboundMessage
from app.messaging.telegram_service.service import TelegramServiceError

__all__ = ["is_den_command", "run"]

_PRIVATE = "Come and see the den: who I've met, when I'm busiest, and what I think of you."
_GROUP = "Tap to open my den: my numbers, my busiest hours, and how I see you."
_NO_LINK = "The den opens from my DMs: message me and send /den there."


def is_den_command(inbound: InboundMessage, deps: ReplyDeps) -> bool:
    if not deps.den_url:
        return False
    word = inbound.text.strip().split(" ")[0].lower()
    return word == "/den" or word.startswith("/den@")


async def run(inbound: InboundMessage, deps: ReplyDeps) -> None:
    private = inbound.chat_type == "private"
    text = _PRIVATE if private else (_GROUP if deps.den_link else _NO_LINK)
    try:
        await deps.telegram.send_den_button(
            inbound.chat_id, text, private=private, url=deps.den_url, link=deps.den_link
        )
    except TelegramServiceError:
        return  # nothing else to do; the command is stored as ignored
