-- Phase 66: Merge two UPDATEs in apply_disposition into a single UPDATE using CASE expressions.
-- When p_increment_streak AND noanswer_streak + 1 >= 5, previously two UPDATEs ran on the same row.
-- Now one UPDATE handles both streak increment and auto-archive status in a single round-trip.
-- Return type (int = new noanswer_streak) and signature are unchanged.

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
