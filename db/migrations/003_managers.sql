-- 003_managers.sql
-- Create public.managers table for role-based access control
-- Apply to BOTH prod and test Supabase projects via SQL Editor

BEGIN;

-- ============================================================
-- 1. Managers table (public schema — shared between bots)
-- ============================================================

CREATE TABLE IF NOT EXISTS public.managers (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    telegram_id bigint NOT NULL UNIQUE,
    name        text NOT NULL,
    real_name   text,
    role        text NOT NULL DEFAULT 'manager',
    is_active   boolean NOT NULL DEFAULT true,
    created_at  timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT managers_role_check
        CHECK (role IN ('owner', 'manager', 'trainee', 'accountant')),
    CONSTRAINT managers_name_length
        CHECK (char_length(name) <= 100),
    CONSTRAINT managers_real_name_length
        CHECK (char_length(real_name) <= 100)
);

-- ============================================================
-- 2. Indexes
-- ============================================================

-- Lookup by telegram_id (ManagerAccessMiddleware, TopicAccessMiddleware)
CREATE INDEX IF NOT EXISTS idx_managers_telegram_id
    ON public.managers (telegram_id);

-- Active managers filtered by role
CREATE INDEX IF NOT EXISTS idx_managers_role_active
    ON public.managers (role) WHERE is_active = true;

-- ============================================================
-- 3. Permissions (same pattern as call_bot schema)
-- ============================================================

GRANT ALL ON public.managers TO anon, authenticated, service_role;
GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO anon, authenticated, service_role;

COMMIT;
