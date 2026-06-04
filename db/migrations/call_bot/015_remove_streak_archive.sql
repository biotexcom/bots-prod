-- 015_remove_streak_archive.sql
-- Remove the broken streak-5 auto-archive from apply_disposition.
--
-- The "5 misses in a row -> archive for 2 months" behaviour never worked
-- (verified prod 2026-06-05): assign_batch resets noanswer_streak to 0 on every
-- recycle so the counter never reached 5, and status='archived' was not excluded
-- by the recall predicate anyway (no status branch, no contact_archived event).
-- Decision (user, locked 2026-06-05): drop the auto-archive entirely. A woman who
-- never answers simply stays in the обзвон rotation and recycles by disposition.
--
-- ONLY the status CASE changes: it now always uses p_status. The streak still
-- increments (harmless metadata); the NOT FOUND guard and every disposition field
-- are unchanged. apply_disposition is defined only in 001 (never redefined later),
-- so this single CREATE OR REPLACE is the whole change. The status CHECK constraint
-- is NOT touched: legacy 'archived' rows must stay valid.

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
        status = p_status,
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
