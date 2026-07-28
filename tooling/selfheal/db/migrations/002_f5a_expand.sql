-- selfheal 002 (f5a EXPAND): lifecycle columns + the `closed` status.
-- Contract CHECKs land in 003, AFTER the one-time re-sort pass (database.md §19).
ALTER TABLE repairs ADD COLUMN result_summary text;
ALTER TABLE repairs ADD COLUMN close_label text;
ALTER TABLE repairs ADD COLUMN close_reason text;

-- 001 named its status CHECK implicitly. DISCOVER it — never guess the name.
DO $$
DECLARE con text;
BEGIN
    SELECT conname INTO con FROM pg_constraint
     WHERE conrelid = 'repairs'::regclass AND contype = 'c'
       AND pg_get_constraintdef(oid) LIKE '%owner_reviewed%';
    IF con IS NULL THEN
        RAISE EXCEPTION 'selfheal 002: no repairs status CHECK carrying owner_reviewed';
    END IF;
    EXECUTE format('ALTER TABLE repairs DROP CONSTRAINT %I', con);
END $$;

ALTER TABLE repairs ADD CONSTRAINT chk_repairs_status CHECK (status IN
    ('open', 'fixed', 'owner_reviewed', 'reverted', 'waiting', 'proposal',
     'closed'));
