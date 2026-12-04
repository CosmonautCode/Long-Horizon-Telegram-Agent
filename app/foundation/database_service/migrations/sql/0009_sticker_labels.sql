CREATE TABLE sticker_packs (
  set_name TEXT PRIMARY KEY,
  description TEXT NOT NULL,
  updated_at INTEGER NOT NULL
);
ALTER TABLE stickers ADD COLUMN note TEXT;
