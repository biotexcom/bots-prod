-- Phase 73: Add last_call_cause for analytics (state+cause vs disposition)

-- 1. Add column to contacts
ALTER TABLE call_bot.contacts
    ADD COLUMN IF NOT EXISTS last_call_cause integer;

-- 2. Add column to contacts_trash
ALTER TABLE call_bot.contacts_trash
    ADD COLUMN IF NOT EXISTS last_call_cause integer;

-- 3. Update mark_called_batch — save cause alongside status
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

-- 4. Update move_to_trash — copy last_call_cause to trash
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
        trash_reason, trashed_by, last_call_status, last_call_cause
    ) VALUES (
        v_contact.phone, v_contact.name, v_contact.city,
        v_contact.age, v_contact.height, v_contact.weight,
        v_contact.children_count, v_contact.cesarean_count,
        v_contact.blood_type,
        p_reason, p_by, v_contact.last_call_status, v_contact.last_call_cause
    );

    DELETE FROM call_bot.contacts WHERE id = p_contact_id;
END;
$$;
