"""SQLite storage for agent memories (``memory_store.db``, separate from ``hyena.db``)."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from app.mind.memory_service.errors import MemoryStoreNotConfigured
from app.mind.memory_service.models.memory import MemoryRecord

__all__ = [
    "add",
    "all_memories",
    "configure",
    "connect",
    "delete",
    "reset",
    "set_about",
    "untagged",
]

_SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content TEXT NOT NULL,
    embedding BLOB NOT NULL,
    source TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""
# Privacy tags, added in plan 04. Old files get them through ALTER TABLE. ``tagged`` is 0
# for memories saved before the tags existed, until the legacy tagging pass has looked at them.
_TAG_COLUMNS = {
    "scope": "TEXT NOT NULL DEFAULT 'global'",
    "about_user_id": "INTEGER",
    "chat_id": "INTEGER",
    "saved_by_user_id": "INTEGER",
    "needs_review": "INTEGER NOT NULL DEFAULT 0",
    "tagged": "INTEGER NOT NULL DEFAULT 0",
    # Plan 05: provenance, self-care summaries, archive, and operator corrections.
    "kind": "TEXT NOT NULL DEFAULT 'memory'",
    "summary_of": "TEXT",
    "archived": "INTEGER NOT NULL DEFAULT 0",
    "source_chat_title": "TEXT",
    "source_chat_type": "TEXT",
    "speaker_name": "TEXT",
    "from_private_dm": "INTEGER NOT NULL DEFAULT 0",
    "marked_false": "INTEGER NOT NULL DEFAULT 0",
}
_COLUMNS = "id, content, embedding, source, created_at, " + ", ".join(_TAG_COLUMNS)

_db_path: Path | None = None


def configure(db_path: Path) -> None:
    """Set the store file and create the schema."""
    global _db_path
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    _db_path = db_path
    with closing(connect()) as conn, conn:
        conn.execute(_SCHEMA)
        have = {row["name"] for row in conn.execute("PRAGMA table_info(memories)")}
        for name, kind in _TAG_COLUMNS.items():
            if name not in have:
                conn.execute(f"ALTER TABLE memories ADD COLUMN {name} {kind}")


def reset() -> None:
    global _db_path
    _db_path = None


def connect() -> sqlite3.Connection:
    if _db_path is None:
        raise MemoryStoreNotConfigured("memory_service.configure(db_path) was not called")
    conn = sqlite3.connect(str(_db_path))
    conn.row_factory = sqlite3.Row
    return conn


_PROVENANCE = {
    "about_user_id", "chat_id", "saved_by_user_id", "source_chat_title", "source_chat_type",
    "speaker_name", "from_private_dm", "kind", "summary_of",
}  # fmt: skip


def add(content: str, embedding: bytes, source: str | None = None, **provenance: object) -> int:
    """Store a memory. ``provenance``: who it is about, where and by whom it was said."""
    unknown = set(provenance) - _PROVENANCE
    if unknown:
        raise ValueError(f"unknown memory fields: {sorted(unknown)}")
    fields = {"content": content, "embedding": sqlite3.Binary(embedding), "source": source,
              "tagged": 1, **provenance}  # fmt: skip
    names = ", ".join(fields)
    marks = ", ".join(f":{name}" for name in fields)
    with closing(connect()) as conn, conn:
        cursor = conn.execute(f"INSERT INTO memories ({names}) VALUES ({marks})", fields)
    return int(cursor.lastrowid)


def all_memories() -> list[MemoryRecord]:
    """Every memory, oldest first."""
    with closing(connect()) as conn:
        rows = conn.execute(f"SELECT {_COLUMNS} FROM memories ORDER BY id").fetchall()
    return [MemoryRecord.model_validate(dict(row)) for row in rows]


def untagged() -> list[MemoryRecord]:
    """Memories saved before the privacy tags, not yet looked at."""
    return [m for m in all_memories() if not m.tagged]


def set_about(memory_id: int, about_user_id: int | None, *, needs_review: bool) -> bool:
    """Set who a memory is about. Marks it tagged."""
    with closing(connect()) as conn, conn:
        cursor = conn.execute(
            "UPDATE memories SET about_user_id = ?, needs_review = ?, tagged = 1 WHERE id = ?",
            (about_user_id, int(needs_review), memory_id),
        )
    return cursor.rowcount > 0


def delete(memory_id: int) -> bool:
    with closing(connect()) as conn, conn:
        cursor = conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
    return cursor.rowcount > 0
