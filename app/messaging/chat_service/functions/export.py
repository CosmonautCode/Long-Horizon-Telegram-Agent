"""Export one chat as JSON (full), Markdown (transcript) or CSV (messages)."""

from __future__ import annotations

import csv
import io
import json
from datetime import UTC, datetime

from app.messaging.chat_service.functions import browse as chat_browse
from app.messaging.chat_service.models.deps import ChatDeps

__all__ = ["FORMATS", "export_chat"]

FORMATS = {"json": "application/json", "md": "text/markdown", "csv": "text/csv"}
_PAGE = 500
_CSV_COLUMNS = ("id", "sent_at", "direction", "origin", "status", "ignore_reason", "text")


def _when(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, UTC).strftime("%Y-%m-%d %H:%M:%S UTC")


async def _all_messages(deps: ChatDeps, chat_id: int, since: int | None, until: int | None):
    messages, before = [], None
    while True:
        page = await deps.messages.page(chat_id, before_id=before, limit=_PAGE)
        messages.extend(page)
        if len(page) < _PAGE:
            break
        before = page[-1].id
    messages.reverse()
    return [
        m
        for m in messages
        if (since is None or m.sent_at >= since) and (until is None or m.sent_at < until)
    ]


async def export_chat(
    deps: ChatDeps, chat_id: int, fmt: str, *, since: int | None = None, until: int | None = None
) -> tuple[str, str, str]:
    """Returns ``(content, media_type, filename)``."""
    if fmt not in FORMATS:
        raise ValueError(f"format must be one of {sorted(FORMATS)}")
    chat = await chat_browse.get_chat(deps, chat_id)
    messages = await _all_messages(deps, chat_id, since, until)
    await deps.audit.add(
        "chat.exported",
        target_type="chat",
        target_id=chat_id,
        detail={"format": fmt, "messages": len(messages)},
    )
    name = f"chat-{chat_id}.{fmt}"
    if fmt == "json":
        body = {"chat": chat.model_dump(), "messages": [m.model_dump() for m in messages]}
        return json.dumps(body, ensure_ascii=False, indent=2), FORMATS[fmt], name
    if fmt == "md":
        lines = [f"# {chat.title or chat.id}", ""]
        for m in messages:
            who = "User" if m.direction == "in" else m.origin.capitalize()
            lines.append(f"**{who}** · {_when(m.sent_at)}  \n{m.text}\n")
        return "\n".join(lines), FORMATS[fmt], name
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(_CSV_COLUMNS)
    for m in messages:
        writer.writerow([getattr(m, column) for column in _CSV_COLUMNS])
    return buffer.getvalue(), FORMATS[fmt], name
