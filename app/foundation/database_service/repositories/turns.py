"""Repository for ``turns`` (one model reply attempt each)."""

from __future__ import annotations

from app.foundation.database_service.errors import RecordNotFound
from app.foundation.database_service.functions import connection
from app.foundation.database_service.models.turn import TurnRecord

__all__ = ["TurnRepository"]

_CREATE_FIELDS = frozenset(
    {
        "source",
        "persona_version_id",
        "sampling_version_id",
        "chat_prompt_id",
        "nudge_text",
        "instructions_text",
        "status",
        "output_text",
        "history_json",
        "finished_at",
        "started_at",
    }
)
_RECENT = """
SELECT * FROM (
  SELECT * FROM turns
  WHERE chat_id = ? AND context_epoch = ? AND status = 'succeeded' AND history_json IS NOT NULL
  ORDER BY id DESC LIMIT ?
) ORDER BY id ASC
"""


def _create(fields: dict[str, object]) -> TurnRecord:
    fields = {"status": "queued", **fields}
    columns = ", ".join(fields)
    marks = ", ".join(f":{name}" for name in fields)
    with connection.write() as conn:
        row = conn.execute(
            f"INSERT INTO turns ({columns}) VALUES ({marks}) RETURNING *", fields
        ).fetchone()
    return TurnRecord.model_validate(dict(row))


def _active(chat_id: int | None) -> list[TurnRecord]:
    with connection.connect() as conn:
        rows = conn.execute(
            "SELECT * FROM turns WHERE status IN ('queued', 'running') "
            "AND (? IS NULL OR chat_id = ?) ORDER BY id",
            (chat_id, chat_id),
        ).fetchall()
    return [TurnRecord.model_validate(dict(row)) for row in rows]


def _update(turn_id: int, fields: dict[str, object]) -> TurnRecord:
    assignments = ", ".join(f"{name} = :{name}" for name in fields)
    with connection.write() as conn:
        row = conn.execute(
            f"UPDATE turns SET {assignments} WHERE id = :id RETURNING *",
            {**fields, "id": turn_id},
        ).fetchone()
    if row is None:
        raise RecordNotFound(f"turn {turn_id} not found")
    return TurnRecord.model_validate(dict(row))


def _fail_unfinished(finished_at: int) -> int:
    with connection.write() as conn:
        cursor = conn.execute(
            "UPDATE turns SET status = 'failed', error_type = 'Interrupted', "
            "error_message = 'the process stopped before the turn finished', finished_at = ? "
            "WHERE status IN ('queued', 'running')",
            (finished_at,),
        )
    return cursor.rowcount


def _get(turn_id: int) -> TurnRecord | None:
    with connection.connect() as conn:
        row = conn.execute("SELECT * FROM turns WHERE id = ?", (turn_id,)).fetchone()
    return TurnRecord.model_validate(dict(row)) if row else None


def _recent(chat_id: int, context_epoch: int, limit: int) -> list[TurnRecord]:
    with connection.connect() as conn:
        rows = conn.execute(_RECENT, (chat_id, context_epoch, limit)).fetchall()
    return [TurnRecord.model_validate(dict(row)) for row in rows]


class TurnRepository:
    """Async access to turns; stateless."""

    async def create(
        self,
        *,
        chat_id: int,
        trigger_message_id: int | None,
        context_epoch: int,
        queued_at: int,
        settings_json: str,
        **extra: object,
    ) -> TurnRecord:
        """New turn, ``queued`` unless ``status`` is given. ``extra`` must be known columns."""
        unknown = set(extra) - _CREATE_FIELDS
        if unknown:
            raise ValueError(f"turn fields cannot be set: {sorted(unknown)}")
        fields = {
            "chat_id": chat_id,
            "trigger_message_id": trigger_message_id,
            "context_epoch": context_epoch,
            "queued_at": queued_at,
            "settings_json": settings_json,
            **extra,
        }
        return await connection.run_sync(_create, fields)

    async def active(self, chat_id: int | None = None) -> list[TurnRecord]:
        """Queued and running turns, oldest first. All chats when ``chat_id`` is ``None``."""
        return await connection.run_sync(_active, chat_id)

    async def mark_running(self, turn_id: int, *, started_at: int) -> TurnRecord:
        fields = {"status": "running", "started_at": started_at}
        return await connection.run_sync(_update, turn_id, fields)

    async def mark_succeeded(
        self,
        turn_id: int,
        *,
        output_text: str,
        history_json: str | None,
        prompt_tokens: int | None,
        completion_tokens: int | None,
        finished_at: int,
        reasoning_text: str | None = None,
        provider: str | None = None,
        model: str | None = None,
        first_token_ms: int | None = None,
        request_id: str | None = None,
        instructions_text: str | None = None,
    ) -> TurnRecord:
        fields = {
            "status": "succeeded",
            "output_text": output_text,
            "history_json": history_json,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "finished_at": finished_at,
            "reasoning_text": reasoning_text,
            "provider": provider,
            "model": model,
            "first_token_ms": first_token_ms,
            "request_id": request_id,
            "instructions_text": instructions_text,
        }
        return await connection.run_sync(_update, turn_id, fields)

    async def fail_unfinished(self, *, finished_at: int) -> int:
        """Mark turns left ``queued`` or ``running`` by a stop or crash as failed."""
        return await connection.run_sync(_fail_unfinished, finished_at)

    async def mark_failed(
        self, turn_id: int, *, error_type: str, error_message: str, finished_at: int
    ) -> TurnRecord:
        fields = {
            "status": "failed",
            "error_type": error_type,
            "error_message": error_message,
            "finished_at": finished_at,
        }
        return await connection.run_sync(_update, turn_id, fields)

    async def mark_cancelled(self, turn_id: int, *, finished_at: int) -> TurnRecord:
        fields = {"status": "cancelled", "finished_at": finished_at}
        return await connection.run_sync(_update, turn_id, fields)

    async def get(self, turn_id: int) -> TurnRecord | None:
        return await connection.run_sync(_get, turn_id)

    async def recent_succeeded(
        self, chat_id: int, *, context_epoch: int, limit: int
    ) -> list[TurnRecord]:
        """The last ``limit`` succeeded turns of one context window, oldest first."""
        if limit <= 0:
            return []
        return await connection.run_sync(_recent, chat_id, context_epoch, limit)
