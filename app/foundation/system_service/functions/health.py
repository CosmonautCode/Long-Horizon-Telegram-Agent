"""Health of every component, the kill switch and the reply pipeline, in one view."""

from __future__ import annotations

from typing import Any

from app.foundation.system_service.models.deps import SystemDeps

__all__ = ["health"]


def _privacy_note(reads_all: bool | None) -> str | None:
    if reads_all is not False:
        return None
    return (
        "Group privacy mode is on: in groups Telegram only sends commands and replies to the bot. "
        "Turn it off in @BotFather (/setprivacy), then remove and re-add the bot to each group."
    )


async def health(deps: SystemDeps) -> dict[str, Any]:
    db = await deps.database.health()
    model = deps.llm.state()
    bot = deps.telegram.state()
    active = await deps.turns.active()
    return {
        "components": [
            {
                "name": "database",
                "ok": db.ok,
                "state": "ok" if db.ok else "error",
                "detail": db.detail or f"schema {db.schema_version}",
            },
            {
                "name": "model",
                "ok": model.state == "ready",
                "state": model.state,
                "detail": model.detail,
                "model": model.model,
                "checked_at": model.checked_at,
            },
            {
                "name": "telegram",
                "ok": bot.state == "polling",
                "state": bot.state,
                "detail": bot.detail or _privacy_note(bot.reads_all_group_messages),
                "bot_username": bot.bot_username,
                "reads_all_group_messages": bot.reads_all_group_messages,
            },
        ],
        "bot_paused": await deps.state.get("bot_paused") == "1",
        "limiter": deps.llm.limiter_usage(),
        "active_turns": [
            {"id": t.id, "chat_id": t.chat_id, "status": t.status, "queued_at": t.queued_at}
            for t in active
        ],
        "data_notice": f"Chat text and sender profiles are sent to {deps.provider_base_url}.",
    }
