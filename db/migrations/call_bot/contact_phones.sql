-- Phase 75a: contact_phones table for multi-phone support

-- 1. Create contact_phones table
CREATE TABLE call_bot.contact_phones (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    contact_id bigint NOT NULL REFERENCES call_bot.contacts(id) ON DELETE CASCADE,
    phone text NOT NULL,
    country_code text NOT NULL DEFAULT 'UZ',
    is_primary boolean NOT NULL DEFAULT false,
    has_telegram boolean NOT NULL DEFAULT false,
    telegram_username text,
    has_whatsapp boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- 2. Index on FK column (Postgres does NOT auto-create)
CREATE INDEX idx_contact_phones_contact_id ON call_bot.contact_phones(contact_id);

-- 3. Constraint: max 5 phones per contact (enforced via trigger)
CREATE OR REPLACE FUNCTION call_bot.check_phone_limit()
RETURNS trigger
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

CREATE TRIGGER trg_phone_limit
    BEFORE INSERT ON call_bot.contact_phones
    FOR EACH ROW EXECUTE FUNCTION call_bot.check_phone_limit();

-- 4. Create contact_phones_trash (same schema, FK → contacts_trash)
CREATE TABLE call_bot.contact_phones_trash (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    contact_trash_id bigint NOT NULL REFERENCES call_bot.contacts_trash(id) ON DELETE CASCADE,
    phone text NOT NULL,
    country_code text NOT NULL DEFAULT 'UZ',
    is_primary boolean NOT NULL DEFAULT false,
    has_telegram boolean NOT NULL DEFAULT false,
    telegram_username text,
    has_whatsapp boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_contact_phones_trash_contact_id ON call_bot.contact_phones_trash(contact_trash_id);

-- 5. Migrate existing contacts.phone → contact_phones (primary, country_code=UZ)
INSERT INTO call_bot.contact_phones (contact_id, phone, country_code, is_primary)
SELECT id, phone, 'UZ', true
FROM call_bot.contacts
WHERE phone IS NOT NULL AND phone != '';

-- 6. RPC: replace_contact_phones — atomic delete + insert
-- Trigger trg_phone_limit works correctly here: DELETE zeros count,
-- then each INSERT row sees only previously-inserted rows (count < 5 for up to 5 rows).
-- App layer validates max 5 before calling this RPC.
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

-- 7. Update move_to_trash — copy phones to trash before deleting contact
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
        phone, name, city, age, height, weight,
        children_count, cesarean_count, blood_type,
        trash_reason, trashed_by, last_call_status, last_call_cause
    ) VALUES (
        v_contact.phone, v_contact.name, v_contact.city,
        v_contact.age, v_contact.height, v_contact.weight,
        v_contact.children_count, v_contact.cesarean_count,
        v_contact.blood_type,
        p_reason, p_by, v_contact.last_call_status, v_contact.last_call_cause
    )
    RETURNING id INTO v_trash_id;

    -- Copy phones to trash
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
