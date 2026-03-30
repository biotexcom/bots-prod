-- Phase 62: Contact Funnel

-- 1. New columns on contacts
ALTER TABLE call_bot.contacts
    ADD COLUMN IF NOT EXISTS disposition text,
    ADD COLUMN IF NOT EXISTS disposition_at timestamptz,
    ADD COLUMN IF NOT EXISTS disposition_by bigint,
    ADD COLUMN IF NOT EXISTS noanswer_streak int DEFAULT 0;

-- 2. Expand CHECK constraint (8 status values)
ALTER TABLE call_bot.contacts
    DROP CONSTRAINT IF EXISTS contacts_status_check;

ALTER TABLE call_bot.contacts
    ADD CONSTRAINT contacts_status_check
    CHECK (status IN ('new', 'assigned', 'called', 'warm', 'hot', 'archived', 'blocked', 'in_program'));

-- 3. Index for assign_batch lazy return (disposition + time)
CREATE INDEX IF NOT EXISTS idx_contacts_disposition_at
    ON call_bot.contacts (disposition, disposition_at)
    WHERE disposition IS NOT NULL;

-- 4. contacts_trash table
CREATE TABLE IF NOT EXISTS call_bot.contacts_trash (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    phone text NOT NULL,
    name text,
    city text,
    age int,
    height int,
    weight int,
    children_count int,
    cesarean_count text,
    blood_type text,
    trash_reason text NOT NULL,
    trashed_at timestamptz DEFAULT now(),
    trashed_by bigint,
    last_call_status text
);

-- 5. RPC: move_to_trash — atomic INSERT + DELETE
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
        phone, name, city, age, height, weight,
        children_count, cesarean_count, blood_type,
        trash_reason, trashed_by, last_call_status
    ) VALUES (
        v_contact.phone, v_contact.name, v_contact.city,
        v_contact.age, v_contact.height, v_contact.weight,
        v_contact.children_count, v_contact.cesarean_count,
        v_contact.blood_type,
        p_reason, p_by, v_contact.last_call_status
    );

    DELETE FROM call_bot.contacts WHERE id = p_contact_id;
END;
$$;

-- 6. RPC: apply_disposition — atomic UPDATE + streak + auto-archive
CREATE OR REPLACE FUNCTION call_bot.apply_disposition(
    p_contact_id bigint,
    p_status text,
    p_disposition text,
    p_disposition_by bigint,
    p_increment_streak boolean DEFAULT false,
    p_reset_streak boolean DEFAULT false
) RETURNS int
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
DECLARE
    v_new_streak int;
BEGIN
    UPDATE call_bot.contacts
    SET status = p_status,
        disposition = p_disposition,
        disposition_at = now(),
        disposition_by = p_disposition_by,
        noanswer_streak = CASE
            WHEN p_reset_streak THEN 0
            WHEN p_increment_streak THEN noanswer_streak + 1
            ELSE noanswer_streak
        END
    WHERE id = p_contact_id
    RETURNING noanswer_streak INTO v_new_streak;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Contact % not found', p_contact_id;
    END IF;

    -- Auto-archive at 5 consecutive no-answers
    IF p_increment_streak AND v_new_streak >= 5 THEN
        UPDATE call_bot.contacts
        SET status = 'archived'
        WHERE id = p_contact_id;
    END IF;

    RETURN v_new_streak;
END;
$$;

-- 7. Updated assign_batch — lazy return via interval check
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
            -- New contacts (never called or returned from disposition)
            status = 'new'
            -- Not reached: return after 3 days
            OR (disposition IN ('no_answer', 'busy', 'phone_off', 'unavailable')
                AND disposition_at < now() - interval '3 days')
            -- Not talked / no audio: return after 1 day
            OR (disposition IN ('not_talked', 'no_audio')
                AND disposition_at < now() - interval '1 day')
            -- Blocked: return after 30 days
            OR (status = 'blocked'
                AND disposition_at < now() - interval '30 days')
            -- Archived: return after 60 days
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
        assigned_at = now()
    FROM locked
    WHERE c.id = locked.id
    RETURNING c.*;
END;
$$;
