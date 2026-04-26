-- 003_dedup_finalization.sql
-- Phase S6 follow-up: DB-level dedup for the remaining two finalization
-- event types. Partial UNIQUE indexes prevent double-write on rapid
-- double-tap when events_isolation by chance doesn't serialize the clicks.
--
-- Already covered by 002_unique_finalization.sql:
--   - contact_joined_program  (idx_unique_contact_joined_program)
--   - contact_archived        (idx_unique_contact_archived)
-- Added here:
--   - contact_not_joined_program
--   - contact_returned_to_queue
--
-- NOT using `CONCURRENTLY` — migration runner wraps in transaction.
-- Plain `CREATE INDEX IF NOT EXISTS` is acceptable: tables are small at
-- this scale, the lock window is negligible, idempotent for re-runs.

CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_contact_not_joined_program
    ON call_bot.candidate_events (contact_id)
    WHERE event_type = 'contact_not_joined_program';

CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_contact_returned_to_queue
    ON call_bot.candidate_events (contact_id)
    WHERE event_type = 'contact_returned_to_queue';
