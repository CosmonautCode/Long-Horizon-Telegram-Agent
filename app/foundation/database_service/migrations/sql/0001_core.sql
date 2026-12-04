CREATE TABLE chats (
  id INTEGER PRIMARY KEY, type TEXT NOT NULL, title TEXT, username TEXT,
  first_seen_at INTEGER NOT NULL, last_message_at INTEGER,
  message_count INTEGER NOT NULL DEFAULT 0,
  context_epoch INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE tg_users (
  id INTEGER PRIMARY KEY, username TEXT, first_name TEXT, last_name TEXT,
  language_code TEXT, is_bot INTEGER NOT NULL DEFAULT 0,
  bio TEXT, bio_fetched_at INTEGER,
  first_seen_at INTEGER NOT NULL, last_seen_at INTEGER NOT NULL
);
CREATE TABLE messages (
  id INTEGER PRIMARY KEY,
  chat_id INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
  tg_message_id INTEGER, tg_update_id INTEGER UNIQUE,
  sender_user_id INTEGER REFERENCES tg_users(id),
  direction TEXT NOT NULL CHECK (direction IN ('in','out')),
  origin TEXT NOT NULL CHECK (origin IN ('user','bot','operator','system')),
  text TEXT NOT NULL, model_text TEXT,
  reply_to_message_id INTEGER REFERENCES messages(id),
  status TEXT NOT NULL, ignore_reason TEXT,
  context_epoch INTEGER NOT NULL, turn_id INTEGER REFERENCES turns(id),
  sent_at INTEGER NOT NULL, recorded_at INTEGER NOT NULL,
  UNIQUE (chat_id, tg_message_id)
);
CREATE TABLE turns (
  id INTEGER PRIMARY KEY,
  chat_id INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
  trigger_message_id INTEGER REFERENCES messages(id),
  status TEXT NOT NULL CHECK (status IN ('queued','running','succeeded','failed','cancelled')),
  context_epoch INTEGER NOT NULL,
  queued_at INTEGER NOT NULL, started_at INTEGER, finished_at INTEGER,
  prompt_tokens INTEGER, completion_tokens INTEGER,
  output_text TEXT, history_json TEXT, error_type TEXT, error_message TEXT,
  settings_json TEXT NOT NULL            -- snapshot of persona + sampling used
);
CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at INTEGER NOT NULL);
CREATE INDEX ix_messages_chat_sent ON messages(chat_id, sent_at);
CREATE INDEX ix_turns_chat_queued ON turns(chat_id, queued_at);
CREATE INDEX ix_chats_last ON chats(last_message_at);
