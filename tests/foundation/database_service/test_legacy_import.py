import sqlite3
from contextlib import closing

from app.foundation.database_service import (
    get_chat_repository,
    get_database_manager,
    get_message_repository,
)
from app.foundation.database_service.functions.legacy_import import to_epoch_ms

LEGACY_SCHEMA = """
CREATE TABLE chats (id INTEGER PRIMARY KEY, chat_type TEXT, title TEXT, message_count INTEGER,
                    last_activity TEXT, created_at TEXT);
CREATE TABLE messages (id INTEGER PRIMARY KEY, chat_id INTEGER, role TEXT, content TEXT,
                       created_at TEXT);
INSERT INTO chats VALUES (-100, 'group', 'Pack', 2, NULL, '2026-11-30T21:55:48+00:00');
INSERT INTO messages VALUES (1, -100, 'user', 'hi', '2026-11-30T21:55:49+00:00');
INSERT INTO messages VALUES (2, -100, 'assistant', 'hello', '2026-11-30 21:55:50');
"""


def _legacy(tmp_path):
    path = tmp_path / "admin.db"
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript(LEGACY_SCHEMA)
    return path


async def test_legacy_chats_and_messages_are_imported_once(db, tmp_path):
    source = _legacy(tmp_path)
    manager = get_database_manager()

    first = await manager.import_legacy(source)
    second = await manager.import_legacy(source)

    messages = await get_message_repository().page(-100)
    chat = await get_chat_repository().get(-100)
    assert first == {"chats": 1, "messages": 2, "skipped": 0}
    assert second == {"chats": 0, "messages": 0, "skipped": 2}
    assert [(m.direction, m.origin, m.status) for m in reversed(messages)] == [
        ("in", "user", "received"),
        ("out", "bot", "sent"),
    ]
    assert chat.message_count == 2


def test_naive_sqlite_timestamps_are_read_as_utc():
    assert to_epoch_ms("2026-11-30 21:55:50") == to_epoch_ms("2026-11-30T21:55:50+00:00")
