"""Repository for the sticker shelf and for messages with buttons."""

from __future__ import annotations

import json
from typing import Any

from app.foundation.common_service.clock import now_ms
from app.foundation.database_service.functions import connection

__all__ = ["StickerRepository"]

_SEEN = """
INSERT INTO stickers (file_unique_id, file_id, emoji, set_name, enabled, seen_count, added_at)
VALUES (:file_unique_id, :file_id, :emoji, :set_name, :enabled, :seen, :added_at)
ON CONFLICT(file_unique_id) DO UPDATE SET file_id = excluded.file_id,
  seen_count = stickers.seen_count + excluded.seen_count
"""


_WITH_PACK = (
    "SELECT s.*, p.description AS pack_description FROM stickers s "
    "LEFT JOIN sticker_packs p ON p.set_name = s.set_name"
)


def _rows(sql: str, params: tuple | dict = ()) -> list[dict[str, Any]]:
    with connection.connect() as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]


def _write(sql: str, params: tuple | dict) -> int:
    with connection.write() as conn:
        return conn.execute(sql, params).rowcount


def _insert(sql: str, params: tuple) -> int:
    with connection.write() as conn:
        return int(conn.execute(sql, params).lastrowid)


class StickerRepository:
    """Async access to stickers and button prompts; stateless."""

    async def remember(
        self,
        file_unique_id: str,
        file_id: str,
        emoji: str | None,
        set_name: str | None,
        *,
        seen: int = 1,
        enabled: bool = False,
    ) -> None:
        """Add a sticker to the shelf (disabled), or count another sighting."""
        params = {"file_unique_id": file_unique_id, "file_id": file_id, "emoji": emoji,
                  "set_name": set_name, "enabled": int(enabled), "seen": seen,
                  "added_at": now_ms()}  # fmt: skip
        await connection.run_sync(_write, _SEEN, params)

    async def all(self) -> list[dict[str, Any]]:
        """Every sticker, with its pack's description (``None`` when the pack has none)."""
        return await connection.run_sync(
            _rows, _WITH_PACK + " ORDER BY s.set_name, s.emoji, s.added_at"
        )

    async def get(self, file_unique_id: str) -> dict[str, Any] | None:
        rows = await connection.run_sync(_rows, _WITH_PACK + " WHERE s.file_unique_id = ?",
                                         (file_unique_id,))  # fmt: skip
        return rows[0] if rows else None

    async def set_note(self, file_unique_id: str, note: str | None) -> bool:
        sql = "UPDATE stickers SET note = ? WHERE file_unique_id = ?"
        return bool(await connection.run_sync(_write, sql, (note, file_unique_id)))

    async def set_pack_description(self, set_name: str, description: str | None) -> None:
        """What the pack's stickers show, e.g. "hyena stickers". Empty removes it."""
        if not description:
            await connection.run_sync(_write, "DELETE FROM sticker_packs WHERE set_name = ?",
                                      (set_name,))  # fmt: skip
            return
        sql = (
            "INSERT INTO sticker_packs (set_name, description, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(set_name) DO UPDATE SET description = excluded.description, "
            "updated_at = excluded.updated_at"
        )
        await connection.run_sync(_write, sql, (set_name, description, now_ms()))

    async def enabled_matching(self, pick: str) -> list[dict[str, Any]]:
        """Enabled stickers whose emoji is ``pick`` or whose label contains it."""
        sql = _WITH_PACK + (
            " WHERE s.enabled = 1 AND (s.emoji = ? OR (s.note IS NOT NULL AND "
            "instr(lower(s.note), lower(?)) > 0))"
        )
        return await connection.run_sync(_rows, sql, (pick, pick))

    async def enabled(self) -> list[dict[str, Any]]:
        sql = _WITH_PACK + " WHERE s.enabled = 1 ORDER BY s.set_name, s.emoji"
        return await connection.run_sync(_rows, sql)

    async def set_enabled(self, file_unique_id: str, enabled: bool) -> bool:
        sql = "UPDATE stickers SET enabled = ? WHERE file_unique_id = ?"
        return bool(await connection.run_sync(_write, sql, (int(enabled), file_unique_id)))

    async def add_buttons(
        self, chat_id: int, tg_message_id: int | None, question: str, choices: list[str]
    ) -> int:
        sql = (
            "INSERT INTO button_prompts (chat_id, tg_message_id, question, choices_json, "
            "created_at) VALUES (?, ?, ?, ?, ?)"
        )
        params = (chat_id, tg_message_id, question, json.dumps(choices), now_ms())
        return await connection.run_sync(_insert, sql, params)

    async def set_button_message(self, prompt_id: int, tg_message_id: int) -> None:
        sql = "UPDATE button_prompts SET tg_message_id = ? WHERE id = ?"
        await connection.run_sync(_write, sql, (tg_message_id, prompt_id))

    async def button_prompt(self, prompt_id: int) -> dict[str, Any] | None:
        rows = await connection.run_sync(
            _rows, "SELECT * FROM button_prompts WHERE id = ?", (prompt_id,)
        )
        if not rows:
            return None
        return {**rows[0], "choices": json.loads(rows[0]["choices_json"])}
