CREATE TABLE diary_entries_new (
  id INTEGER PRIMARY KEY,
  chat_id INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
  day TEXT NOT NULL,
  author TEXT NOT NULL CHECK (author IN ('yeena', 'nightly', 'manual', 'daytime')),
  text TEXT NOT NULL,
  embedding BLOB,
  created_at INTEGER NOT NULL,
  covers_until INTEGER
);
INSERT INTO diary_entries_new (id, chat_id, day, author, text, embedding, created_at)
  SELECT id, chat_id, day, author, text, embedding, created_at FROM diary_entries;
DROP TABLE diary_entries;
ALTER TABLE diary_entries_new RENAME TO diary_entries;
CREATE INDEX ix_diary_chat_day ON diary_entries(chat_id, day);
CREATE INDEX ix_diary_created ON diary_entries(created_at);
CREATE TRIGGER diary_append_only BEFORE UPDATE OF text ON diary_entries
BEGIN
  SELECT RAISE(ABORT, 'diary entries are append-only');
END;
