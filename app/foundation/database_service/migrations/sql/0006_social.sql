CREATE TABLE soul_entries (
  id INTEGER PRIMARY KEY,
  text TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('pending', 'active', 'rejected', 'removed')),
  proposed_turn_id INTEGER REFERENCES turns(id) ON DELETE SET NULL,
  proposed_chat_id INTEGER,
  created_at INTEGER NOT NULL,
  decided_at INTEGER
);
CREATE INDEX ix_soul_status ON soul_entries(status);

CREATE TABLE diary_entries (
  id INTEGER PRIMARY KEY,
  chat_id INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
  day TEXT NOT NULL,
  author TEXT NOT NULL CHECK (author IN ('yeena', 'nightly', 'manual')),
  text TEXT NOT NULL,
  embedding BLOB,
  created_at INTEGER NOT NULL
);
CREATE INDEX ix_diary_chat_day ON diary_entries(chat_id, day);
CREATE INDEX ix_diary_created ON diary_entries(created_at);
CREATE TRIGGER diary_append_only BEFORE UPDATE OF text ON diary_entries
BEGIN
  SELECT RAISE(ABORT, 'diary entries are append-only');
END;

CREATE TABLE person_aliases (
  user_id INTEGER NOT NULL REFERENCES tg_users(id) ON DELETE CASCADE,
  alias TEXT NOT NULL COLLATE NOCASE,
  source TEXT NOT NULL CHECK (source IN ('tool', 'operator')),
  created_at INTEGER NOT NULL,
  PRIMARY KEY (user_id, alias)
);
CREATE INDEX ix_alias ON person_aliases(alias);

CREATE TABLE todo_items (
  id INTEGER PRIMARY KEY,
  scope TEXT NOT NULL CHECK (scope IN ('global', 'chat')),
  chat_id INTEGER REFERENCES chats(id) ON DELETE CASCADE,
  text TEXT NOT NULL CHECK (length(text) BETWEEN 1 AND 300),
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'done')),
  position INTEGER NOT NULL DEFAULT 0,
  created_at INTEGER NOT NULL,
  done_at INTEGER,
  CHECK ((scope = 'global') = (chat_id IS NULL))
);
CREATE INDEX ix_todo_scope ON todo_items(scope, chat_id, status, position);

ALTER TABLE relationships ADD COLUMN label TEXT;
ALTER TABLE relationships ADD COLUMN label_reason TEXT;
ALTER TABLE relationships ADD COLUMN label_changed_at INTEGER;
ALTER TABLE relationships ADD COLUMN interactions INTEGER NOT NULL DEFAULT 0;
ALTER TABLE relationships ADD COLUMN feeling INTEGER NOT NULL DEFAULT 0;
ALTER TABLE relationships ADD COLUMN opinion TEXT;
ALTER TABLE relationships ADD COLUMN private_dms INTEGER NOT NULL DEFAULT 0;
ALTER TABLE relationship_events ADD COLUMN feeling_before INTEGER;
ALTER TABLE relationship_events ADD COLUMN feeling_after INTEGER;
ALTER TABLE relationship_events ADD COLUMN opinion TEXT;

UPDATE relationships SET level = CASE
  WHEN trust >= 80 THEN 'trusted'
  WHEN trust >= 60 THEN 'friend'
  WHEN trust >= 40 THEN 'acquaintance'
  WHEN trust >= 25 THEN 'stranger'
  WHEN trust >= 10 THEN 'wary'
  ELSE 'dangerous' END;
UPDATE relationships SET interactions = scored_messages;
