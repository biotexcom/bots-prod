-- 002_unique_finalization.sql
-- Phase S6 Phase 6/8: DB-level dedup for terminal events + in_program_at column.
--
-- Partial unique indexes prevent double-write on finalization
-- (defends against double-tap / stale keyboard / cross-trainee race —
-- pre-mortem CRITICAL#2). FinaleService catches `asyncpg.UniqueViolationError`
-- and translates to `FinalePreconditionsNotMet` (already finalized) so the
-- handler shows a bilingual "already done" toast instead of a generic error.
--
-- NOT using `CONCURRENTLY` — `db/migrate.py::run_migrations` wraps every
-- migration file in a single `conn.transaction()` (advisory-lock-protected),
-- and `CREATE INDEX CONCURRENTLY` is forbidden inside a transaction block.
-- Plain CREATE INDEX is fine here: candidate_events row count is small
-- (events per contact, hundreds of contacts in the pipeline at any time).
--
-- Adds `contacts.in_program_at timestamptz NULL` so `FinaleService` can record
-- the join timestamp atomically with the event INSERT (`final-flow.md` §"При
-- `[✅ Попала в программу]` — одна транзакция").
--
-- Idempotent (IF NOT EXISTS / ADD COLUMN IF NOT EXISTS).

ALTER TABLE call_bot.contacts
    ADD COLUMN IF NOT EXISTS in_program_at timestamptz;

CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_contact_joined_program
    ON call_bot.candidate_events (contact_id)
    WHERE event_type = 'contact_joined_program';

CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_contact_archived
    ON call_bot.candidate_events (contact_id)
    WHERE event_type = 'contact_archived';
