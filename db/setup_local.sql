-- db/setup_local.sql
-- One-time setup for local Postgres (dev + test databases).
-- NOT a migration runner — applies full call_bot schema as final state.
-- Idempotent: uses CREATE ... IF NOT EXISTS and CREATE OR REPLACE.
-- Do NOT include Supabase-specific SQL (GRANT, RLS, anon/authenticated roles).

-- ============================================================
-- 1. Schema
-- ============================================================

CREATE SCHEMA IF NOT EXISTS call_bot;

-- ============================================================
-- 2. contacts table
-- ============================================================

CREATE TABLE IF NOT EXISTS call_bot.contacts (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name            text,
    city            text,
    age             integer,
    height          integer,
    weight          integer,
    children_count  integer,
    cesarean_count  integer,
    blood_type      text,
    status          text NOT NULL DEFAULT 'new',
    assigned_to     bigint,
    assigned_at     timestamptz,
    last_call_status text,
    last_call_cause integer,
    disposition     text,
    disposition_at  timestamptz,
    disposition_by  bigint,
    noanswer_streak integer NOT NULL DEFAULT 0,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT contacts_status_check
        CHECK (status IN ('new', 'assigned', 'called', 'warm', 'hot', 'archived', 'blocked', 'in_program')),
    CONSTRAINT contacts_name_length CHECK (char_length(name) <= 100),
    CONSTRAINT contacts_blood_type_length CHECK (char_length(blood_type) <= 10)
);

-- ============================================================
-- 3. contacts_trash table
-- ============================================================

CREATE TABLE IF NOT EXISTS call_bot.contacts_trash (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name            text,
    city            text,
    age             integer,
    height          integer,
    weight          integer,
    children_count  integer,
    cesarean_count  integer,
    blood_type      text,
    trash_reason    text NOT NULL,
    trashed_at      timestamptz DEFAULT now(),
    trashed_by      bigint,
    last_call_status text,
    last_call_cause  integer
);

-- ============================================================
-- 4. contact_phones table + trigger
-- ============================================================

CREATE TABLE IF NOT EXISTS call_bot.contact_phones (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    contact_id      bigint NOT NULL REFERENCES call_bot.contacts(id) ON DELETE CASCADE,
    phone           text NOT NULL,
    country_code    text NOT NULL DEFAULT 'UZ',
    is_primary      boolean NOT NULL DEFAULT false,
    has_telegram    boolean NOT NULL DEFAULT false,
    telegram_username text,
    has_whatsapp    boolean NOT NULL DEFAULT false,
    created_at      timestamptz NOT NULL DEFAULT now()
);

-- ============================================================
-- 5. contact_phones_trash table
-- ============================================================

CREATE TABLE IF NOT EXISTS call_bot.contact_phones_trash (
    id                  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    contact_trash_id    bigint NOT NULL REFERENCES call_bot.contacts_trash(id) ON DELETE CASCADE,
    phone               text NOT NULL,
    country_code        text NOT NULL DEFAULT 'UZ',
    is_primary          boolean NOT NULL DEFAULT false,
    has_telegram        boolean NOT NULL DEFAULT false,
    telegram_username   text,
    has_whatsapp        boolean NOT NULL DEFAULT false,
    created_at          timestamptz NOT NULL DEFAULT now()
);

-- ============================================================
-- 6. managers table (Phase 77a — moved from public.managers)
-- ============================================================

CREATE TABLE IF NOT EXISTS call_bot.managers (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    telegram_id     bigint NOT NULL UNIQUE,
    pseudonym       text NOT NULL,
    real_name       text,
    email           text,
    email_password  text,
    spreadsheet_id  text,
    unitalk_login   text,
    unitalk_password text,
    sip_line        text,
    role            text NOT NULL DEFAULT 'trainee',
    is_active       boolean NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now()
);

-- ============================================================
-- 7. Indexes
-- ============================================================

-- contacts: assign_batch keyset scan
CREATE INDEX IF NOT EXISTS idx_contacts_status_id
    ON call_bot.contacts (status, id);

-- contacts: lookup by assigned_to (batch release, reconcile)
CREATE INDEX IF NOT EXISTS idx_contacts_assigned_to
    ON call_bot.contacts (assigned_to)
    WHERE status = 'assigned';

-- contacts: lazy return eligibility scan
CREATE INDEX IF NOT EXISTS idx_contacts_disposition_at
    ON call_bot.contacts (disposition, disposition_at)
    WHERE disposition IS NOT NULL;

-- contact_phones: FK lookup (Postgres does NOT auto-create on FK)
CREATE INDEX IF NOT EXISTS idx_contact_phones_contact_id
    ON call_bot.contact_phones(contact_id);

-- contact_phones: dedup check during CSV import
CREATE INDEX IF NOT EXISTS idx_contact_phones_phone
    ON call_bot.contact_phones(phone);

-- contact_phones_trash: FK lookup
CREATE INDEX IF NOT EXISTS idx_contact_phones_trash_contact_id
    ON call_bot.contact_phones_trash(contact_trash_id);

-- managers.telegram_id: no separate index — UNIQUE constraint already creates one

-- ============================================================
-- 8. Triggers: set_updated_at on contacts
-- ============================================================

CREATE OR REPLACE FUNCTION call_bot.set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_contacts_updated_at ON call_bot.contacts;
CREATE TRIGGER trg_contacts_updated_at
    BEFORE UPDATE ON call_bot.contacts
    FOR EACH ROW
    EXECUTE FUNCTION call_bot.set_updated_at();

-- Trigger: max 5 phones per contact
CREATE OR REPLACE FUNCTION call_bot.check_phone_limit()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
BEGIN
    IF (SELECT count(*) FROM call_bot.contact_phones WHERE contact_id = NEW.contact_id) >= 5 THEN
        RAISE EXCEPTION 'Maximum 5 phones per contact';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_phone_limit ON call_bot.contact_phones;
CREATE TRIGGER trg_phone_limit
    BEFORE INSERT ON call_bot.contact_phones
    FOR EACH ROW EXECUTE FUNCTION call_bot.check_phone_limit();

-- ============================================================
-- 9. RPC Functions
-- ============================================================

-- assign_batch: fetch + lock + assign contacts to a trainee.
-- Phase 77a fix: also resets disposition/streak on re-assignment.
CREATE OR REPLACE FUNCTION call_bot.assign_batch(
    p_telegram_id bigint,
    p_count integer,
    p_after_id bigint DEFAULT 0
) RETURNS SETOF call_bot.contacts
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
BEGIN
    RETURN QUERY
    WITH locked AS (
        SELECT id
        FROM call_bot.contacts
        WHERE id > p_after_id
        AND (
            status = 'new'
            OR (disposition IN ('no_answer', 'busy', 'phone_off', 'unavailable')
                AND disposition_at < now() - interval '3 days')
            OR (disposition IN ('not_talked', 'no_audio')
                AND disposition_at < now() - interval '1 day')
            OR (status = 'blocked'
                AND disposition_at < now() - interval '30 days')
            OR (status = 'archived'
                AND disposition_at < now() - interval '60 days')
        )
        ORDER BY id
        LIMIT p_count
        FOR UPDATE SKIP LOCKED
    )
    UPDATE call_bot.contacts c
    SET status = 'assigned',
        assigned_to = p_telegram_id,
        assigned_at = now(),
        disposition = NULL,
        disposition_at = NULL,
        disposition_by = NULL,
        noanswer_streak = 0,
        last_call_status = NULL
    FROM locked
    WHERE c.id = locked.id
    RETURNING c.*;
END;
$$;

-- mark_called_batch: bulk mark contacts as called with optional SIP cause codes.
CREATE OR REPLACE FUNCTION call_bot.mark_called_batch(
    p_ids bigint[],
    p_statuses text[],
    p_causes integer[] DEFAULT NULL
)
RETURNS void
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
BEGIN
    IF array_length(p_ids, 1) IS DISTINCT FROM array_length(p_statuses, 1) THEN
        RAISE EXCEPTION 'p_ids and p_statuses must have the same length';
    END IF;

    IF p_causes IS NOT NULL THEN
        UPDATE call_bot.contacts AS c
        SET status = 'called',
            last_call_status = v.status,
            last_call_cause = v.cause
        FROM unnest(p_ids, p_statuses, p_causes) AS v(id, status, cause)
        WHERE c.id = v.id;
    ELSE
        UPDATE call_bot.contacts AS c
        SET status = 'called',
            last_call_status = v.status
        FROM unnest(p_ids, p_statuses) AS v(id, status)
        WHERE c.id = v.id;
    END IF;
END;
$$;

-- apply_disposition: atomic disposition update with streak management and auto-archive.
CREATE OR REPLACE FUNCTION call_bot.apply_disposition(
    p_contact_id bigint,
    p_status text,
    p_disposition text,
    p_disposition_by bigint,
    p_increment_streak boolean DEFAULT false,
    p_reset_streak boolean DEFAULT false
) RETURNS integer
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
DECLARE
    v_new_streak integer;
BEGIN
    UPDATE call_bot.contacts
    SET
        noanswer_streak = CASE
            WHEN p_reset_streak THEN 0
            WHEN p_increment_streak THEN noanswer_streak + 1
            ELSE noanswer_streak
        END,
        status = CASE
            WHEN p_increment_streak AND noanswer_streak + 1 >= 5 THEN 'archived'
            ELSE p_status
        END,
        disposition = p_disposition,
        disposition_at = now(),
        disposition_by = p_disposition_by
    WHERE id = p_contact_id
    RETURNING noanswer_streak INTO v_new_streak;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Contact % not found', p_contact_id;
    END IF;

    RETURN v_new_streak;
END;
$$;

-- move_to_trash: atomically move contact + phones to trash tables.
CREATE OR REPLACE FUNCTION call_bot.move_to_trash(
    p_contact_id bigint,
    p_reason text,
    p_by bigint
) RETURNS void
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
DECLARE
    v_contact call_bot.contacts%ROWTYPE;
    v_trash_id bigint;
BEGIN
    SELECT * INTO v_contact FROM call_bot.contacts WHERE id = p_contact_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Contact % not found', p_contact_id;
    END IF;

    INSERT INTO call_bot.contacts_trash (
        name, city, age, height, weight,
        children_count, cesarean_count, blood_type,
        trash_reason, trashed_by, last_call_status, last_call_cause
    ) VALUES (
        v_contact.name, v_contact.city,
        v_contact.age, v_contact.height, v_contact.weight,
        v_contact.children_count, v_contact.cesarean_count,
        v_contact.blood_type,
        p_reason, p_by, v_contact.last_call_status, v_contact.last_call_cause
    )
    RETURNING id INTO v_trash_id;

    INSERT INTO call_bot.contact_phones_trash (
        contact_trash_id, phone, country_code, is_primary,
        has_telegram, telegram_username, has_whatsapp, created_at
    )
    SELECT
        v_trash_id, phone, country_code, is_primary,
        has_telegram, telegram_username, has_whatsapp, created_at
    FROM call_bot.contact_phones
    WHERE contact_id = p_contact_id;

    DELETE FROM call_bot.contacts WHERE id = p_contact_id;
END;
$$;

-- replace_contact_phones: atomic delete + insert of all phones for a contact.
CREATE OR REPLACE FUNCTION call_bot.replace_contact_phones(
    p_contact_id bigint,
    p_phones jsonb
) RETURNS SETOF call_bot.contact_phones
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
BEGIN
    DELETE FROM call_bot.contact_phones WHERE contact_id = p_contact_id;

    RETURN QUERY
    INSERT INTO call_bot.contact_phones (
        contact_id, phone, country_code, is_primary,
        has_telegram, telegram_username, has_whatsapp
    )
    SELECT
        p_contact_id,
        (p->>'phone')::text,
        COALESCE(p->>'country_code', 'UZ'),
        COALESCE((p->>'is_primary')::boolean, false),
        COALESCE((p->>'has_telegram')::boolean, false),
        p->>'telegram_username',
        COALESCE((p->>'has_whatsapp')::boolean, false)
    FROM jsonb_array_elements(p_phones) AS p
    RETURNING *;
END;
$$;
