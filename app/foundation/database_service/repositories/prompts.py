"""Repository for immutable prompt versions: personas, sampling, per-chat prompts."""

from __future__ import annotations

from typing import Any

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.functions import connection

__all__ = ["PromptVersionRepository"]

_TABLES = {"persona": "persona_versions", "sampling": "sampling_versions", "chat": "chat_prompts"}


def _insert(table: str, fields: dict[str, Any]) -> dict[str, Any]:
    fields = {**fields, "created_at": now_ms()}
    columns = ", ".join(fields)
    marks = ", ".join(f":{name}" for name in fields)
    with connection.write() as conn:
        row = conn.execute(
            f"INSERT INTO {table} ({columns}) VALUES ({marks}) RETURNING *", fields
        ).fetchone()
    return dict(row)


def _get(table: str, version_id: int) -> dict[str, Any] | None:
    with connection.connect() as conn:
        row = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (version_id,)).fetchone()
    return dict(row) if row else None


def _list(table: str, chat_id: int | None, limit: int) -> list[dict[str, Any]]:
    where = "WHERE chat_id = ?" if chat_id is not None else ""
    params: tuple = (chat_id, limit) if chat_id is not None else (limit,)
    with connection.connect() as conn:
        rows = conn.execute(
            f"SELECT * FROM {table} {where} ORDER BY id DESC LIMIT ?", params
        ).fetchall()
    return [dict(row) for row in rows]


def _usage(column: str) -> dict[int, int]:
    with connection.connect() as conn:
        rows = conn.execute(
            f"SELECT {column} AS id, COUNT(*) AS n FROM turns WHERE {column} IS NOT NULL "
            f"GROUP BY {column}"
        ).fetchall()
    return {row["id"]: row["n"] for row in rows}


class PromptVersionRepository:
    """Async access to prompt versions. Rows are never updated; stateless."""

    async def add_persona(self, *, name: str, text: str, label: str | None) -> dict[str, Any]:
        fields = {"name": name, "text": text, "label": label}
        return await connection.run_sync(_insert, _TABLES["persona"], fields)

    async def add_sampling(self, *, json: str, label: str | None) -> dict[str, Any]:
        fields = {"json": json, "label": label}
        return await connection.run_sync(_insert, _TABLES["sampling"], fields)

    async def add_chat_prompt(self, *, chat_id: int, mode: str, text: str) -> dict[str, Any]:
        fields = {"chat_id": chat_id, "mode": mode, "text": text}
        return await connection.run_sync(_insert, _TABLES["chat"], fields)

    async def get(self, kind: str, version_id: int) -> dict[str, Any] | None:
        """``kind`` is ``persona``, ``sampling`` or ``chat``."""
        return await connection.run_sync(_get, _TABLES[kind], version_id)

    async def list(
        self, kind: str, *, chat_id: int | None = None, limit: int = 100
    ) -> list[dict[str, Any]]:
        return await connection.run_sync(_list, _TABLES[kind], chat_id, limit)

    async def turn_counts(self, kind: str) -> dict[int, int]:
        """How many turns used each version (for the version tables in the console)."""
        column = {"persona": "persona_version_id", "sampling": "sampling_version_id"}.get(
            kind, "chat_prompt_id"
        )
        return await connection.run_sync(_usage, column)
