-- 013_batch_distribution.sql
-- Atomic batch assignment via FOR UPDATE SKIP LOCKED
-- Apply to BOTH test and prod:
--   supabase db push --db-url $TEST_DB_URL
--   supabase db push --db-url $PROD_DB_URL

BEGIN;

-- 1. New columns
ALTER TABLE call_bot.contacts
    ADD COLUMN IF NOT EXISTS assigned_to bigint,
    ADD COLUMN IF NOT EXISTS assigned_at timestamptz,
    ADD COLUMN IF NOT EXISTS last_call_status text;

-- 2. Cleanup legacy 'not_reached' BEFORE constraint change
UPDATE call_bot.contacts SET status = 'new' WHERE status = 'not_reached';

-- 3. Update CHECK constraint — add 'assigned', remove 'not_reached'
ALTER TABLE call_bot.contacts
    DROP CONSTRAINT IF EXISTS contacts_status_check;

ALTER TABLE call_bot.contacts
    ADD CONSTRAINT contacts_status_check
    CHECK (status IN ('new', 'assigned', 'called'));

-- 4. Index on assigned_to for release/get_assigned queries
CREATE INDEX IF NOT EXISTS idx_contacts_assigned_to
    ON call_bot.contacts (assigned_to)
    WHERE status = 'assigned';

-- 5. Composite index for assign_batch() — status equality + id range scan
-- NOTE: idx_contacts_status from 002 was dropped in 007_drop_orphaned_status_index.sql
CREATE INDEX IF NOT EXISTS idx_contacts_status_id
    ON call_bot.contacts (status, id);

-- 6. RPC function: atomically assign N free contacts after cursor
CREATE OR REPLACE FUNCTION call_bot.assign_batch(
    p_telegram_id bigint,
    p_count integer,
    p_after_id bigint DEFAULT 0
) RETURNS SETOF call_bot.contacts
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
BEGIN
    RETURN QUERY
    WITH locked AS (
        SELECT id
        FROM call_bot.contacts
        WHERE status = 'new' AND id > p_after_id
        ORDER BY id
        LIMIT p_count
        FOR UPDATE SKIP LOCKED
    )
    UPDATE call_bot.contacts c
    SET status = 'assigned',
        assigned_to = p_telegram_id,
        assigned_at = now()
    FROM locked
    WHERE c.id = locked.id
    RETURNING c.*;
END;
$$;

COMMIT;
