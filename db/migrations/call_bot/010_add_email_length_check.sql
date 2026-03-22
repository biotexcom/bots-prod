-- 010_add_email_length_check.sql
-- Add length CHECK on managers.email for consistency with other text columns
-- Apply to BOTH prod and test Supabase projects via SQL Editor

ALTER TABLE public.managers
    ADD CONSTRAINT managers_email_length
    CHECK (email IS NULL OR char_length(email) <= 255);
