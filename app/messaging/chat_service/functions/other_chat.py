"""Which chat a chat tool reads: this one, or another chat Yeena is in (by person or group name).

Rules for another chat:
- only chats he is still in (not left);
- never for a wary or dangerous person (nobody uses him to snoop);
- a private DM of someone who keeps DMs private is only readable from inside that DM.
"""

from __future__ import annotations

from app.foundation.common_service.models.tools import ToolContext
from app.foundation.database_service.models import ChatRecord
from app.foundation.database_service.repositories import (
    ChatFilter,
    ChatPeopleRepository,
    ChatRepository,
    RelationshipRepository,
)

__all__ = ["Reach", "resolve"]

_chats = ChatRepository()
_people = ChatPeopleRepository()
_relationships = RelationshipRepository()
_CLOSED = {"wary", "dangerous"}
_GROUPS = ("group", "supergroup")


class Reach:
    """The chat to read, how to name it, and whether it is the current chat."""

    def __init__(self, chat_id: int, label: str, here: bool):
        self.chat_id = chat_id
        self.label = label
        self.here = here


async def _group(name: str) -> ChatRecord | None:
    found = await _chats.list(limit=50, filters=ChatFilter(q=name, archived=None))
    groups = [c for c in found if c.type in _GROUPS]
    exact = [c for c in groups if (c.title or "").casefold() == name.casefold()]
    picked = exact or groups
    return picked[0] if len(picked) == 1 else None


async def _find(name: str) -> ChatRecord | None:
    person = await _people.find_known(name)
    if person is not None:
        chat = await _chats.get(person["id"])  # a DM's chat id is the person's user id
        if chat is not None and chat.type == "private":
            return chat
    return await _group(name)


async def resolve(where: ToolContext, chat: str | None) -> Reach | str:
    """The chat to read, or the reason (said to the model) why it cannot be read."""
    name = " ".join((chat or "").split()).lstrip("@")
    here = Reach(where.chat_id, "this chat", True)
    if not name or name.casefold() in {"this", "this chat", "here"}:
        return here
    if where.level in _CLOSED:
        return "You only look at this chat with them."
    found = await _find(name)
    if found is None:
        return f"You're not in a chat with or called {name!r}."
    if found.id == where.chat_id:
        return here
    if found.left_at is not None:
        return f"You left {found.title or name}; you can't read it now."
    label = f"your DM with {found.title}" if found.type == "private" else (found.title or name)
    if found.type == "private":
        rel = await _relationships.get(found.id)
        if rel is not None and rel.private_dms:
            return (
                f"{found.title} keeps your DMs private. Use what you know about them, but "
                "don't read or repeat that chat."
            )
    return Reach(found.id, label, False)
