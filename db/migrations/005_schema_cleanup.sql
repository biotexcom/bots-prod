-- 005_schema_cleanup.sql
-- Cleanup: drop unused indexes, add missing constraints, composite index
-- Apply to BOTH prod and test Supabase projects

BEGIN;

-- ============================================================
-- 1. Drop redundant index (UNIQUE constraint covers telegram_id)
-- ============================================================

DROP INDEX IF EXISTS public.idx_managers_telegram_id;

-- ============================================================
-- 2. Drop unused is_active index (partial idx_managers_role_active covers it)
-- ============================================================

DROP INDEX IF EXISTS public.idx_managers_is_active;

-- ============================================================
-- 3. Fix role CHECK — all 4 roles
-- ============================================================

ALTER TABLE public.managers DROP CONSTRAINT IF EXISTS managers_role_check;
ALTER TABLE public.managers ADD CONSTRAINT managers_role_check
    CHECK (role IN ('owner', 'manager', 'trainee', 'accountant'));

-- ============================================================
-- 4. Add CHECK on cesarean_count
-- ============================================================

ALTER TABLE call_bot.contacts ADD CONSTRAINT contacts_cesarean_count_check
    CHECK (cesarean_count IS NULL OR cesarean_count IN ('0', '1', '2', 'больше'));

-- ============================================================
-- 5. Add range CHECKs on integer columns
-- ============================================================

ALTER TABLE call_bot.contacts ADD CONSTRAINT contacts_age_range
    CHECK (age IS NULL OR (age >= 0 AND age <= 100));
ALTER TABLE call_bot.contacts ADD CONSTRAINT contacts_height_range
    CHECK (height IS NULL OR (height >= 0 AND height <= 250));
ALTER TABLE call_bot.contacts ADD CONSTRAINT contacts_weight_range
    CHECK (weight IS NULL OR (weight >= 0 AND weight <= 300));
ALTER TABLE call_bot.contacts ADD CONSTRAINT contacts_children_count_range
    CHECK (children_count IS NULL OR (children_count >= 0 AND children_count <= 20));

-- ============================================================
-- 6. Replace single-column status index with composite (status, id)
--    Optimizes get_batch(): WHERE status = 'new' ORDER BY id LIMIT N
-- ============================================================

DROP INDEX IF EXISTS call_bot.idx_contacts_status;
CREATE INDEX IF NOT EXISTS idx_contacts_status_id
    ON call_bot.contacts (status, id);

COMMIT;
