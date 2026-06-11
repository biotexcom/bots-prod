-- 016_assign_batch_excludes_fresh_ads.sql
-- AD4 gate (b): fresh (never-called) ad leads flow ONLY through
-- assign_priority_batch — the normal step must never pick a parked /
-- deactivation-released fresh ad lead into a non-pool manager's list.
-- p_ad_sources comes from Python (AD_SOURCES in libs/common/ad_sources.py —
-- single source, no drift). The DEFAULT is rollback safety only: an old image
-- calling the 3-arg signature keeps the gate on.
-- DROP+CREATE (not OR REPLACE): adding a parameter would otherwise create an
-- overload and a 3-arg call becomes ambiguous ("function is not unique").
-- Never edits applied 013 (database.md rule 18).

DROP FUNCTION IF EXISTS call_bot.assign_batch(bigint, integer, bigint);

CREATE FUNCTION call_bot.assign_batch(
    p_telegram_id bigint,
    p_count integer,
    p_after_id bigint DEFAULT 0,
    p_ad_sources text[] DEFAULT ARRAY['telegram_ad']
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
        AND has_uz_phone = true
        -- AD4: exclude FRESH ad leads. coalesce keeps NULL-source (ordinary)
        -- rows eligible — `NULL = ANY(...)` is NULL, and NOT(NULL) would
        -- otherwise drop the whole normal base.
        AND NOT (coalesce(source = ANY(p_ad_sources), false)
                 AND ad_first_called_at IS NULL)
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
