-- 007: ad-lead origin marker + first-real-call marker (AD2).
-- All nullable adds → backward-read safe (database.md §19). The WRITE to
-- ad_first_called_at lives in AD3; this migration only ADDS the columns.
SET search_path = call_bot, public;

ALTER TABLE call_bot.contacts       ADD COLUMN IF NOT EXISTS source text;
ALTER TABLE call_bot.contacts       ADD COLUMN IF NOT EXISTS ad_first_called_at timestamptz;
ALTER TABLE call_bot.contacts_trash ADD COLUMN IF NOT EXISTS source text;
ALTER TABLE call_bot.contacts_trash ADD COLUMN IF NOT EXISTS ad_first_called_at timestamptz;

-- Round-robin scan: max(assigned_at) per manager over ad-source contacts.
CREATE INDEX IF NOT EXISTS idx_contacts_source_assigned
    ON call_bot.contacts (assigned_to, assigned_at DESC)
    WHERE source IS NOT NULL;

-- move_to_trash: now copies source + ad_first_called_at so trashed ad
-- contacts stay countable. Body is otherwise IDENTICAL to the live 005
-- version (which preserves the original contact id into contacts_trash).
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
BEGIN
    SELECT * INTO v_contact FROM call_bot.contacts WHERE id = p_contact_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Contact % not found', p_contact_id;
    END IF;

    INSERT INTO call_bot.contacts_trash (
        id, name, city, age, height, weight,
        children_count, cesarean_count, blood_type,
        trash_reason, trashed_by, last_call_status, last_call_cause,
        source, ad_first_called_at
    ) VALUES (
        v_contact.id, v_contact.name, v_contact.city,
        v_contact.age, v_contact.height, v_contact.weight,
        v_contact.children_count, v_contact.cesarean_count,
        v_contact.blood_type,
        p_reason, p_by, v_contact.last_call_status, v_contact.last_call_cause,
        v_contact.source, v_contact.ad_first_called_at
    );

    INSERT INTO call_bot.contact_phones_trash (
        contact_trash_id, phone, country_code, is_primary,
        has_telegram, telegram_username, has_whatsapp, created_at
    )
    SELECT
        v_contact.id, phone, country_code, is_primary,
        has_telegram, telegram_username, has_whatsapp, created_at
    FROM call_bot.contact_phones
    WHERE contact_id = p_contact_id;

    DELETE FROM call_bot.contacts WHERE id = p_contact_id;
END;
$$;
