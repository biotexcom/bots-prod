-- 007_drop_orphaned_status_index.sql
-- Drop orphaned composite index: no query filters by status
-- Apply to BOTH prod and test Supabase projects via SQL Editor

BEGIN;

-- idx_contacts_status_id was built for WHERE status = 'new' ORDER BY id
-- but get_batch_after() only does WHERE id > ? ORDER BY id (uses PK)
-- No repository method filters by status — index is write-only overhead
DROP INDEX IF EXISTS call_bot.idx_contacts_status_id;

COMMIT;
