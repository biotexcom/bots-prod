-- 006_callback_recycle.sql
-- Phase S6 review fix: add `contacts.available_from` column + recycle path in
-- assign_batch for HOT/WARM contacts returned to the queue.
--
-- Without this, [↩️ В обзвон] writes status='hot|warm' + assigned_to=NULL,
-- but assign_batch has no branch that matches it → contact disappears from
-- the obzvon batch forever. Code in `ReturnToQueueService.return_to_queue`
-- references `contacts.available_from` which migration 005 did not add —
-- the UPDATE crashes with UndefinedColumnError on the first call.

-- ============================================================
-- 1. Add available_from column
-- ============================================================
ALTER TABLE call_bot.contacts
    ADD COLUMN IF NOT EXISTS available_from date;

-- ============================================================
-- 2. Replace assign_batch — recycle HOT/WARM with available_from gate
-- ============================================================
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
            OR (status IN ('hot', 'warm')
                AND assigned_to IS NULL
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
        ORDER BY (CASE WHEN status = 'new' THEN 0 ELSE 1 END), id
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
        last_call_status = NULL,
        available_from = NULL
    FROM locked
    WHERE c.id = locked.id
    RETURNING c.*;
END;
$$;
