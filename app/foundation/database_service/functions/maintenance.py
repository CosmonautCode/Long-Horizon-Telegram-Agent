"""Database statistics, retention clean-up and the backup file list."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.foundation.database_service.functions import connection

__all__ = ["DAY_MS", "list_backups", "retention", "stats"]

DAY_MS = 24 * 60 * 60 * 1000
_TABLES = ("chats", "tg_users", "messages", "turns", "feedback", "audit_log", "summaries")


def stats() -> dict[str, Any]:
    path = connection.get_db_path()
    wal = path.with_name(path.name + "-wal")
    with connection.connect() as conn:
        counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in _TABLES}
    return {
        "db_bytes": path.stat().st_size if path.exists() else 0,
        "wal_bytes": wal.stat().st_size if wal.exists() else 0,
        "rows": counts,
    }


def retention(
    *,
    now: int,
    trace_days: int | None,
    ignored_days: int | None,
    message_days: int | None,
    dry_run: bool,
) -> dict[str, int]:
    """Count (dry run) or apply the clean-up. ``None`` days disables that rule."""
    rules: list[tuple[str, str, str, int | None]] = [
        (
            "traces",
            "turns",
            "reasoning_text IS NOT NULL OR instructions_text IS NOT NULL",
            trace_days,
        ),
        (
            "ignored_group_messages",
            "messages",
            "status = 'ignored' AND chat_id < 0 AND direction = 'in'",
            ignored_days,
        ),
        ("messages", "messages", "1 = 1", message_days),
    ]
    result: dict[str, int] = {}
    with connection.write() as conn:
        for name, table, condition, days in rules:
            if days is None:
                continue
            column = "queued_at" if table == "turns" else "sent_at"
            where = f"({condition}) AND {column} < ?"
            cutoff = now - days * DAY_MS
            result[name] = conn.execute(
                f"SELECT COUNT(*) FROM {table} WHERE {where}", (cutoff,)
            ).fetchone()[0]
            if dry_run:
                continue
            if name == "traces":
                conn.execute(
                    "UPDATE turns SET reasoning_text = NULL, instructions_text = NULL "
                    f"WHERE {where}",
                    (cutoff,),
                )
            else:
                doomed = f"SELECT id FROM messages WHERE {where}"
                conn.execute(
                    f"UPDATE turns SET trigger_message_id = NULL WHERE trigger_message_id IN "
                    f"({doomed})",
                    (cutoff,),
                )
                conn.execute(
                    f"UPDATE messages SET reply_to_message_id = NULL WHERE reply_to_message_id IN "
                    f"({doomed})",
                    (cutoff,),
                )
                conn.execute(f"DELETE FROM messages WHERE {where}", (cutoff,))
    return result


def list_backups(backup_dir: Path) -> list[dict[str, Any]]:
    if not backup_dir.exists():
        return []
    files = sorted(backup_dir.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [{"name": f.name, "bytes": f.stat().st_size, "mtime": f.stat().st_mtime} for f in files]
