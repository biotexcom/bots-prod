-- fix-2 §4.11: the ✅ trace that survives a crash.
--
-- The press redraws the card INSTANTLY and does the heavy work behind it. A
-- dead process cannot page the error topic and a freshly restarted one
-- remembers nothing, so one row per confirm-in-flight is the minimal trace: a
-- startup lifespan step finds the leftovers, pages, and repaints the card back
-- to the real state. The row is DELETED the moment the background work lands.
--
-- No replay machinery by owner ruling («я исправлю сразу сам») — this table is
-- a tombstone, not a queue.

CREATE TABLE IF NOT EXISTS call_bot.unfinished_confirms (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    contact_id bigint NOT NULL
        REFERENCES call_bot.contacts(id) ON DELETE CASCADE,
    manager_id bigint NOT NULL,
    facts jsonb,
    confirm_msg_id bigint NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- database.md §1 / postgres-patterns: Postgres indexes no FK on its own.
CREATE INDEX IF NOT EXISTS idx_unfinished_confirms_contact
    ON call_bot.unfinished_confirms (contact_id);
-- The startup sweep reads by age.
CREATE INDEX IF NOT EXISTS idx_unfinished_confirms_created
    ON call_bot.unfinished_confirms (created_at);
