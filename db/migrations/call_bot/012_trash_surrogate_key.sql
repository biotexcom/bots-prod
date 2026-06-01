-- 012_trash_surrogate_key.sql
-- Bug fix: contacts_trash.id was the PRIMARY KEY holding the preserved contact
-- id (since 005). Re-archiving a contact whose id already exists in trash ->
-- UniqueViolation -> trash-disposition buttons crash. Archive must be an
-- append-only journal: one contact may be archived many times (same or
-- different reasons; analytics group by contact number + date/reason).
-- Give contacts_trash a surrogate PK (trash_id); keep `id` as the now
-- NON-UNIQUE original contact number; re-point contact_phones_trash FK to
-- trash_id. Idempotent (guard on trash_id column existence).
SET search_path = call_bot, public;

DO $$
DECLARE
    v_fk_name text;
BEGIN
    -- Idempotency guard.
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'call_bot'
          AND table_name = 'contacts_trash'
          AND column_name = 'trash_id'
    ) THEN
        RETURN;
    END IF;

    -- 1. Drop FK contact_phones_trash.contact_trash_id -> contacts_trash.id
    --    (auto-named by Postgres; look up dynamically, like migration 005).
    SELECT conname INTO v_fk_name
    FROM pg_constraint
    WHERE conrelid = 'call_bot.contact_phones_trash'::regclass
      AND contype = 'f'
      AND confrelid = 'call_bot.contacts_trash'::regclass;
    IF v_fk_name IS NOT NULL THEN
        EXECUTE format(
            'ALTER TABLE call_bot.contact_phones_trash DROP CONSTRAINT %I',
            v_fk_name
        );
    END IF;

    -- 2. Drop old PK on id (the preserved contact number).
    ALTER TABLE call_bot.contacts_trash DROP CONSTRAINT contacts_trash_pkey;

    -- 3. Add surrogate identity + make it PK (IDENTITY backfills existing rows
    --    with unique sequential values; implies NOT NULL).
    ALTER TABLE call_bot.contacts_trash
        ADD COLUMN trash_id bigint GENERATED ALWAYS AS IDENTITY;
    ALTER TABLE call_bot.contacts_trash
        ADD CONSTRAINT contacts_trash_pkey PRIMARY KEY (trash_id);

    -- 4. Index the now-non-unique contact number (read paths still query it:
    --    get_by_id_any WHERE id=$1; candidate_events join e.contact_id=ct.id).
    CREATE INDEX IF NOT EXISTS idx_contacts_trash_contact_number
        ON call_bot.contacts_trash (id);

    -- 5. Remap phones. contact_trash_id currently holds the contact number
    --    (== old contacts_trash.id, which is UNIQUE today because it was the
    --    PK) -> set it to the matching surrogate. 1:1, unambiguous.
    UPDATE call_bot.contact_phones_trash cpt
    SET contact_trash_id = ct.trash_id
    FROM call_bot.contacts_trash ct
    WHERE cpt.contact_trash_id = ct.id;

    -- 6. Re-add FK to the surrogate.
    ALTER TABLE call_bot.contact_phones_trash
        ADD CONSTRAINT contact_phones_trash_contact_trash_id_fkey
        FOREIGN KEY (contact_trash_id)
        REFERENCES call_bot.contacts_trash (trash_id) ON DELETE CASCADE;
END
$$;

-- 7. Replace move_to_trash: id is no longer a key (gets the contact number,
--    duplicates allowed); link phones to the generated trash_id. Body is
--    otherwise identical to the live 007 version (keeps source +
--    ad_first_called_at). CREATE OR REPLACE is idempotent.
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
    )
    RETURNING trash_id INTO v_trash_id;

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
