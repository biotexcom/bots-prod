-- 009: set ad_first_called_at on the FIRST real call (AD3).
-- COALESCE => written once, never overwritten on later calls; idempotent
-- against duplicate webhooks. mark_called (the live-webhook path) is an inline
-- UPDATE in contact_repo.py and gets the same COALESCE there. System errors
-- (NOMONEY/BUSYOUT) never reach this function (excluded upstream), so they
-- never burn the first touch.
SET search_path = call_bot, public;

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
            last_call_cause = v.cause,
            ad_first_called_at = COALESCE(c.ad_first_called_at, now())
        FROM unnest(p_ids, p_statuses, p_causes) AS v(id, status, cause)
        WHERE c.id = v.id;
    ELSE
        UPDATE call_bot.contacts AS c
        SET status = 'called',
            last_call_status = v.status,
            ad_first_called_at = COALESCE(c.ad_first_called_at, now())
        FROM unnest(p_ids, p_statuses) AS v(id, status)
        WHERE c.id = v.id;
    END IF;
END;
$$;
