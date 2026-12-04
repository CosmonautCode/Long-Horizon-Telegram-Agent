CREATE TABLE stickers (
  file_unique_id TEXT PRIMARY KEY,
  file_id TEXT NOT NULL,
  emoji TEXT,
  set_name TEXT,
  enabled INTEGER NOT NULL DEFAULT 0,
  seen_count INTEGER NOT NULL DEFAULT 0,
  added_at INTEGER NOT NULL
);
CREATE INDEX ix_stickers_emoji ON stickers(enabled, emoji);

CREATE TABLE button_prompts (
  id INTEGER PRIMARY KEY,
  chat_id INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
  tg_message_id INTEGER,
  question TEXT NOT NULL,
  choices_json TEXT NOT NULL,
  created_at INTEGER NOT NULL
);

ALTER TABLE tg_users ADD COLUMN timezone TEXT;
ALTER TABLE scheduled_messages ADD COLUMN kind TEXT NOT NULL DEFAULT 'message';
ALTER TABLE scheduled_messages ADD COLUMN note TEXT;
