CREATE TABLE outbox (
  id INTEGER PRIMARY KEY,
  source_chat_id INTEGER REFERENCES chats(id) ON DELETE SET NULL,
  source_user_id INTEGER,
  target_chat_id INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
  text TEXT NOT NULL,
  why TEXT,
  on_request INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL CHECK (status IN ('pending', 'sent', 'rejected', 'failed', 'expired')),
  error TEXT,
  turn_id INTEGER REFERENCES turns(id) ON DELETE SET NULL,
  created_at INTEGER NOT NULL,
  decided_at INTEGER,
  sent_tg_message_id INTEGER
);
CREATE INDEX ix_outbox_status ON outbox(status, created_at);
CREATE INDEX ix_outbox_target ON outbox(target_chat_id, created_at);

CREATE TABLE person_links (
  id INTEGER PRIMARY KEY,
  user_a INTEGER NOT NULL REFERENCES tg_users(id) ON DELETE CASCADE,
  user_b INTEGER NOT NULL REFERENCES tg_users(id) ON DELETE CASCADE,
  kind TEXT NOT NULL,
  reason TEXT,
  source TEXT NOT NULL CHECK (source IN ('yeena', 'operator')),
  source_chat_id INTEGER,
  source_user_id INTEGER,
  created_at INTEGER NOT NULL,
  updated_at INTEGER NOT NULL,
  UNIQUE (user_a, user_b),
  CHECK (user_a < user_b)
);

ALTER TABLE tg_users ADD COLUMN no_outreach INTEGER NOT NULL DEFAULT 0;
ALTER TABLE chats ADD COLUMN outreach_direct INTEGER NOT NULL DEFAULT 0;
