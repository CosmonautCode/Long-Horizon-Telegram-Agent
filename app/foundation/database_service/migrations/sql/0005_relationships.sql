CREATE TABLE relationships (
  user_id INTEGER PRIMARY KEY REFERENCES tg_users(id) ON DELETE CASCADE,
  trust INTEGER NOT NULL DEFAULT 25,
  sentiment REAL NOT NULL DEFAULT 0,
  level TEXT NOT NULL DEFAULT 'stranger',
  messages_since_review INTEGER NOT NULL DEFAULT 0,
  scored_messages INTEGER NOT NULL DEFAULT 0,
  locked INTEGER NOT NULL DEFAULT 0,
  enabled INTEGER NOT NULL DEFAULT 1,
  notes_json TEXT,
  last_message_at INTEGER,
  last_review_at INTEGER,
  last_decay_at INTEGER,
  created_at INTEGER NOT NULL,
  updated_at INTEGER NOT NULL
);
CREATE INDEX ix_relationships_level ON relationships(level);

CREATE TABLE relationship_events (
  id INTEGER PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES tg_users(id) ON DELETE CASCADE,
  chat_id INTEGER,
  kind TEXT NOT NULL CHECK (kind IN ('review', 'decay', 'operator', 'reset')),
  trust_before INTEGER NOT NULL, trust_after INTEGER NOT NULL,
  level_before TEXT NOT NULL, level_after TEXT NOT NULL,
  sentiment REAL, reason TEXT, signals_json TEXT,
  created_at INTEGER NOT NULL
);
CREATE INDEX ix_relationship_events_user ON relationship_events(user_id, created_at);
CREATE INDEX ix_relationship_events_at ON relationship_events(created_at);

CREATE TABLE message_sentiment (
  message_id INTEGER PRIMARY KEY REFERENCES messages(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL,
  score REAL NOT NULL,
  label TEXT NOT NULL,
  created_at INTEGER NOT NULL
);
CREATE INDEX ix_message_sentiment_user ON message_sentiment(user_id, created_at);
