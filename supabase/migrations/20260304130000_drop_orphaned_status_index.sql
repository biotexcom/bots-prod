-- Drop orphaned composite index: no query filters by status
-- idx_contacts_status_id was built for WHERE status = 'new' ORDER BY id
-- but get_batch_after() only does WHERE id > ? ORDER BY id (uses PK)

DROP INDEX IF EXISTS call_bot.idx_contacts_status_id;
