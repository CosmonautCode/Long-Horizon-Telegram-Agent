"""The operator's to-do lists: add, edit, tick, reorder, delete. Validated here."""

from __future__ import annotations

from typing import Any

from app.foundation.database_service.errors import RecordNotFound
from app.foundation.database_service.repositories import AuditRepository, TodoRepository
from app.mind.social_service.errors import TodoNotFound

__all__ = ["add", "delete", "listing", "reorder", "update"]

_SCOPES = {"global", "chat"}


def _scope(scope: str, chat_id: int | None) -> int | None:
    if scope not in _SCOPES:
        raise ValueError("scope must be global or chat")
    if (scope == "chat") != (chat_id is not None):
        raise ValueError("a chat list needs a chat id; the global list takes none")
    return chat_id


def _text(text: str) -> str:
    text = " ".join(text.split())
    if not 1 <= len(text) <= 300:
        raise ValueError("a to-do item needs 1 to 300 characters")
    return text


async def listing(todos: TodoRepository, scope: str, chat_id: int | None) -> list[dict]:
    return await todos.list(scope, _scope(scope, chat_id))


async def add(
    todos: TodoRepository, audit: AuditRepository, scope: str, chat_id: int | None, text: str
) -> dict[str, Any]:
    item = await todos.add(scope, _scope(scope, chat_id), _text(text))
    await audit.add("todo.added", target_type="todo", target_id=item["id"],
                    detail={"scope": scope, "chat_id": chat_id})  # fmt: skip
    return item


async def update(todos: TodoRepository, item_id: int, changes: dict[str, Any]) -> dict:
    fields = {k: v for k, v in changes.items() if v is not None}
    if "text" in fields:
        fields["text"] = _text(fields["text"])
    if "status" in fields and fields["status"] not in {"open", "done"}:
        raise ValueError("status must be open or done")
    try:
        return await todos.update(item_id, **fields)
    except RecordNotFound as err:
        raise TodoNotFound(f"no to-do item {item_id}") from err


async def reorder(todos: TodoRepository, ids: list[int]) -> None:
    await todos.reorder(ids)


async def delete(todos: TodoRepository, item_id: int) -> None:
    try:
        await todos.delete(item_id)
    except RecordNotFound as err:
        raise TodoNotFound(f"no to-do item {item_id}") from err
