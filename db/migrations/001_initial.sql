-- 001_initial.sql
-- Create call_bot schema + contacts table + updated_at trigger
-- Apply to BOTH prod and test Supabase projects via SQL Editor

BEGIN;

-- ============================================================
-- 1. Schema creation + permissions
-- ============================================================

CREATE SCHEMA IF NOT EXISTS call_bot;

GRANT USAGE ON SCHEMA call_bot TO postgres, anon, authenticated, service_role;

-- ============================================================
-- 2. Contacts table
-- ============================================================

CREATE TABLE IF NOT EXISTS call_bot.contacts (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    phone           text        NOT NULL,
    name            text,
    city            text,
    age             integer,
    height          integer,
    weight          integer,
    children_count  integer,
    has_cesarean    boolean,
    blood_type      text,
    source          text,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT contacts_phone_length CHECK (char_length(phone) <= 20),
    CONSTRAINT contacts_name_length CHECK (char_length(name) <= 100),
    CONSTRAINT contacts_city_length CHECK (char_length(city) <= 100),
    CONSTRAINT contacts_blood_type_length CHECK (char_length(blood_type) <= 10),
    CONSTRAINT contacts_source_length CHECK (char_length(source) <= 20)
);

-- ============================================================
-- 3. Unique index on phone for deduplication
-- ============================================================

CREATE UNIQUE INDEX IF NOT EXISTS idx_contacts_phone
    ON call_bot.contacts (phone);

-- ============================================================
-- 4. Auto-update trigger
-- ============================================================

CREATE OR REPLACE FUNCTION call_bot.set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE TRIGGER trg_contacts_updated_at
    BEFORE UPDATE ON call_bot.contacts
    FOR EACH ROW
    EXECUTE FUNCTION call_bot.set_updated_at();

-- ============================================================
-- 5. Permissions on tables + sequences
-- ============================================================

GRANT ALL ON ALL TABLES IN SCHEMA call_bot TO anon, authenticated, service_role;
GRANT ALL ON ALL SEQUENCES IN SCHEMA call_bot TO anon, authenticated, service_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA call_bot GRANT ALL ON TABLES TO anon, authenticated, service_role;
ALTER DEFAULT PRIVILEGES IN SCHEMA call_bot GRANT ALL ON SEQUENCES TO anon, authenticated, service_role;

COMMIT;
