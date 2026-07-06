-- 100 %-coverage LLM accounting log (foundation §10 / 1a design §4.6).
-- One row per LLM call across every surface (provider = gemini | claude).
-- tokens_* are bigint (database.md #3 "bigint not int") — corrects the design
-- §4.6 `integer` (plan-review finding 2026-07-03, confirmed).
-- contact_id has NO FK by design: an accounting log must survive a contact
-- deletion and may record usage before/without a contacts row.
CREATE TABLE IF NOT EXISTS call_bot.llm_usage (
  id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  provider     text NOT NULL,
  surface      text NOT NULL,
  contact_id   bigint,
  tokens_in    bigint NOT NULL DEFAULT 0,
  tokens_out   bigint NOT NULL DEFAULT 0,
  cost_usd     numeric(10,4) NOT NULL DEFAULT 0,
  purpose      text,
  created_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_llm_usage_provider ON call_bot.llm_usage (provider, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_llm_usage_contact  ON call_bot.llm_usage (contact_id) WHERE contact_id IS NOT NULL;
