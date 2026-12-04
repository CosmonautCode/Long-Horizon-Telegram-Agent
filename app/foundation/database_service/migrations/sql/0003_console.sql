-- Admin console: chat controls, versioned prompts, tags, feedback, audit, schedules, search.
ALTER TABLE chats ADD COLUMN mode TEXT NOT NULL DEFAULT 'active';
ALTER TABLE chats ADD COLUMN paused_until INTEGER;
ALTER TABLE chats ADD COLUMN chat_prompt_id INTEGER;
ALTER TABLE chats ADD COLUMN sampling_version_id INTEGER;
ALTER TABLE chats ADD COLUMN nudge_text TEXT;
ALTER TABLE chats ADD COLUMN share_profile INTEGER NOT NULL DEFAULT 1;
ALTER TABLE chats ADD COLUMN notes TEXT;
ALTER TABLE chats ADD COLUMN unread_count INTEGER NOT NULL DEFAULT 0;
ALTER TABLE chats ADD COLUMN last_read_at INTEGER;
ALTER TABLE chats ADD COLUMN archived_at INTEGER;
ALTER TABLE chats ADD COLUMN left_at INTEGER;

ALTER TABLE tg_users ADD COLUMN access TEXT NOT NULL DEFAULT 'default';
ALTER TABLE tg_users ADD COLUMN notes TEXT;

ALTER TABLE messages ADD COLUMN edited_at INTEGER;
ALTER TABLE messages ADD COLUMN deleted_at INTEGER;

ALTER TABLE turns ADD COLUMN source TEXT NOT NULL DEFAULT 'telegram';
ALTER TABLE turns ADD COLUMN persona_version_id INTEGER;
ALTER TABLE turns ADD COLUMN sampling_version_id INTEGER;
ALTER TABLE turns ADD COLUMN chat_prompt_id INTEGER;
ALTER TABLE turns ADD COLUMN nudge_text TEXT;
ALTER TABLE turns ADD COLUMN instructions_text TEXT;

CREATE TABLE persona_versions (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, text TEXT NOT NULL, label TEXT,
  created_at INTEGER NOT NULL
);
CREATE TABLE sampling_versions (
  id INTEGER PRIMARY KEY, label TEXT, json TEXT NOT NULL, created_at INTEGER NOT NULL
);
CREATE TABLE chat_prompts (
  id INTEGER PRIMARY KEY,
  chat_id INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
  mode TEXT NOT NULL CHECK (mode IN ('append', 'replace')),
  text TEXT NOT NULL,
  created_at INTEGER NOT NULL
);
CREATE TABLE app_state (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at INTEGER NOT NULL);
CREATE TABLE tags (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, color TEXT NOT NULL DEFAULT '#8a8f98'
);
CREATE TABLE chat_tags (
  chat_id INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
  tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
  PRIMARY KEY (chat_id, tag_id)
);
CREATE TABLE feedback (
  id INTEGER PRIMARY KEY,
  message_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
  source TEXT NOT NULL, score INTEGER NOT NULL CHECK (score IN (-1, 0, 1)),
  created_at INTEGER NOT NULL,
  UNIQUE (message_id, source)
);
CREATE TABLE audit_log (
  id INTEGER PRIMARY KEY, at INTEGER NOT NULL, action TEXT NOT NULL,
  target_type TEXT, target_id TEXT, detail_json TEXT
);
CREATE TABLE scheduled_messages (
  id INTEGER PRIMARY KEY,
  chat_id INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
  text TEXT NOT NULL, send_at INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'sent', 'failed', 'cancelled')),
  message_id INTEGER, error TEXT, created_at INTEGER NOT NULL
);
CREATE TABLE canned_replies (id INTEGER PRIMARY KEY, title TEXT NOT NULL, text TEXT NOT NULL);
CREATE TABLE summaries (
  id INTEGER PRIMARY KEY,
  chat_id INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
  summary TEXT NOT NULL, topics_json TEXT NOT NULL DEFAULT '[]', sentiment REAL,
  message_count INTEGER NOT NULL, created_at INTEGER NOT NULL
);

-- Plan-01 key/value persona and sampling become version 1 (fresh databases are seeded later).
INSERT INTO persona_versions (name, text, label, created_at)
  SELECT json_extract(value, '$.name'), json_extract(value, '$.text'), 'seed', updated_at
  FROM settings WHERE key = 'prompt.persona';
INSERT INTO sampling_versions (label, json, created_at)
  SELECT 'seed', value, updated_at FROM settings WHERE key = 'prompt.sampling';
INSERT INTO app_state (key, value, updated_at)
  SELECT 'active_persona_version_id', CAST(MAX(id) AS TEXT), 0 FROM persona_versions
  HAVING MAX(id) IS NOT NULL;
INSERT INTO app_state (key, value, updated_at)
  SELECT 'active_sampling_version_id', CAST(MAX(id) AS TEXT), 0 FROM sampling_versions
  HAVING MAX(id) IS NOT NULL;

CREATE VIRTUAL TABLE messages_fts USING fts5(
  text, content = 'messages', content_rowid = 'id', tokenize = 'unicode61 remove_diacritics 2'
);
INSERT INTO messages_fts (rowid, text) SELECT id, text FROM messages;
CREATE TRIGGER messages_fts_insert AFTER INSERT ON messages BEGIN
  INSERT INTO messages_fts (rowid, text) VALUES (new.id, new.text);
END;
CREATE TRIGGER messages_fts_delete AFTER DELETE ON messages BEGIN
  INSERT INTO messages_fts (messages_fts, rowid, text) VALUES ('delete', old.id, old.text);
END;
CREATE TRIGGER messages_fts_update AFTER UPDATE OF text ON messages BEGIN
  INSERT INTO messages_fts (messages_fts, rowid, text) VALUES ('delete', old.id, old.text);
  INSERT INTO messages_fts (rowid, text) VALUES (new.id, new.text);
END;

CREATE INDEX ix_turns_source_queued ON turns(source, queued_at);
CREATE INDEX ix_turns_status ON turns(status);
CREATE INDEX ix_messages_sender_sent ON messages(sender_user_id, sent_at);
CREATE INDEX ix_messages_status ON messages(status);
CREATE INDEX ix_audit_at ON audit_log(at);
CREATE INDEX ix_scheduled_due ON scheduled_messages(status, send_at);
CREATE INDEX ix_chat_prompts_chat ON chat_prompts(chat_id);
