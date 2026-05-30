-- 010: priority pick of FRESH ad leads for the two-step batch build (AD3).
-- Step 1 of the build calls this; step 2 (assign_batch) fills the remainder.
-- Eligibility mirrors assign_batch's recycle predicate (so a recycled ad lead
-- is still grabbed) AND requires assigned_to IS NULL (already-assigned ad leads
-- float via resume_batch instead). Newest interest first (id DESC). FOR UPDATE
-- SKIP LOCKED prevents two trainees grabbing the same lead. Finalized contacts
-- excluded (same NOT EXISTS as assign_batch). p_sources is AD_SOURCES from Python.
SET search_path = call_bot, public;

CREATE OR REPLACE FUNCTION call_bot.assign_priority_batch(
    p_telegram_id bigint,
    p_count integer,
    p_sources text[]
) RETURNS SETOF call_bot.contacts
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
BEGIN
    RETURN QUERY
    WITH locked AS (
        SELECT id
        FROM call_bot.contacts
        WHERE source = ANY(p_sources)
          AND ad_first_called_at IS NULL
          AND assigned_to IS NULL
          AND (
              status = 'new'
              OR (disposition IN ('no_answer', 'busy', 'phone_off', 'unavailable')
                  AND disposition_at < now() - interval '3 days')
              OR (disposition IN ('not_talked', 'no_audio')
                  AND disposition_at < now() - interval '1 day')
              OR (status = 'blocked'
                  AND disposition_at < now() - interval '30 days')
              OR (status IN ('hot', 'warm')
                  AND (available_from IS NULL OR available_from <= CURRENT_DATE))
          )
          AND NOT EXISTS (
              SELECT 1 FROM call_bot.candidate_events
              WHERE contact_id = call_bot.contacts.id
                AND event_type IN (
                    'contact_archived',
                    'contact_joined_program',
                    'contact_not_joined_program'
                )
          )
        ORDER BY id DESC
        LIMIT p_count
        FOR UPDATE SKIP LOCKED
    ),
    updated AS (
        UPDATE call_bot.contacts c
        SET status = 'assigned',
            assigned_to = p_telegram_id,
            assigned_at = now(),
            disposition = NULL,
            disposition_at = NULL,
            disposition_by = NULL,
            noanswer_streak = 0,
            last_call_status = NULL,
            available_from = NULL
        FROM locked
        WHERE c.id = locked.id
        RETURNING c.*
    )
    -- UPDATE ... RETURNING does NOT preserve the CTE ORDER BY; re-sort the
    -- final result so the freshest (highest id) ad lead is always first.
    SELECT * FROM updated ORDER BY id DESC;
END;
$$;
