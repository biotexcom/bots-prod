-- 001_initial.sql
-- Create contacts table and updated_at trigger

CREATE TABLE IF NOT EXISTS contacts (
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

-- Index on phone for deduplication lookups
CREATE UNIQUE INDEX IF NOT EXISTS idx_contacts_phone ON contacts (phone);

-- Trigger to auto-update updated_at on row modification
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE TRIGGER trg_contacts_updated_at
    BEFORE UPDATE ON contacts
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();
