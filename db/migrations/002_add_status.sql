-- 002_add_status.sql
-- Add status column to contacts for tracking call progress
-- Apply to BOTH prod and test Supabase projects via SQL Editor

BEGIN;

-- ============================================================
-- 1. Add status column with default 'new'
-- ============================================================

ALTER TABLE call_bot.contacts
    ADD COLUMN IF NOT EXISTS status text NOT NULL DEFAULT 'new';

ALTER TABLE call_bot.contacts
    ADD CONSTRAINT contacts_status_check
    CHECK (status IN ('new', 'called', 'not_reached'));

-- ============================================================
-- 2. Index on status for filtering (BatchService queries by status)
-- ============================================================

CREATE INDEX IF NOT EXISTS idx_contacts_status
    ON call_bot.contacts (status);

COMMIT;
