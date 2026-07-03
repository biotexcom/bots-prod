-- Conduit total-capture archive (foundation §10 / 1a design §4.4).
-- CODE writes exactly one row per inbound file, unconditionally, before the
-- model runs. content_hash is a dedup LOOKUP, NOT unique — one row per
-- OCCURRENCE (a second girl's identical bytes must not collapse into one row).
CREATE TABLE IF NOT EXISTS call_bot.files (
  id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  contact_id       bigint REFERENCES call_bot.contacts(id) ON DELETE SET NULL,
  category         text NOT NULL DEFAULT 'unclassified',
  telegram_file_id text,
  gs_uri           text,
  content_hash     text NOT NULL,
  mime             text,
  size_bytes       bigint,
  source           text NOT NULL,
  created_at       timestamptz NOT NULL DEFAULT now(),
  created_by       bigint
);
CREATE INDEX IF NOT EXISTS idx_files_hash    ON call_bot.files (content_hash);
CREATE INDEX IF NOT EXISTS idx_files_contact ON call_bot.files (contact_id, created_at DESC);
-- Supports the FileRef resolution "latest row by telegram_file_id" (1a §4.1 / D1).
CREATE INDEX IF NOT EXISTS idx_files_tg      ON call_bot.files (telegram_file_id, id DESC);
