-- Phase 75b: Drop phone column from contacts + contacts_trash
-- Bot code now reads phones from contact_phones table

-- 1. Index on contact_phones.phone for dedup queries (import CSV)
CREATE INDEX idx_contact_phones_phone ON call_bot.contact_phones(phone);

-- 2. Drop phone from contacts
ALTER TABLE call_bot.contacts DROP COLUMN phone;

-- 3. Drop phone from contacts_trash
ALTER TABLE call_bot.contacts_trash DROP COLUMN phone;

-- 4. Update move_to_trash — no longer copies phone column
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
