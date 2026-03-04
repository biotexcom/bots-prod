-- 006_managers_telegram_id_unique.sql
-- Ensure telegram_id has UNIQUE constraint (was in 003 CREATE TABLE, but may be missing)
-- Apply to BOTH prod and test Supabase projects via SQL Editor

BEGIN;

ALTER TABLE public.managers
    DROP CONSTRAINT IF EXISTS managers_telegram_id_key;

ALTER TABLE public.managers
    ADD CONSTRAINT managers_telegram_id_key UNIQUE (telegram_id);

COMMIT;
