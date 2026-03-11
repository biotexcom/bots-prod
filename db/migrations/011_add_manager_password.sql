-- 011_add_manager_password.sql
-- Add password column to managers table
-- Apply to BOTH prod and test Supabase projects via SQL Editor

ALTER TABLE public.managers ADD COLUMN IF NOT EXISTS password text;

ALTER TABLE public.managers ADD CONSTRAINT managers_password_length
    CHECK (char_length(password) <= 100);
