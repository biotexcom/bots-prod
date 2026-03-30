CREATE OR REPLACE FUNCTION call_bot.mark_called_batch(
    p_ids bigint[],
    p_statuses text[]
)
RETURNS void
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
BEGIN
    IF array_length(p_ids, 1) IS DISTINCT FROM array_length(p_statuses, 1) THEN
        RAISE EXCEPTION 'p_ids and p_statuses must have the same length';
    END IF;

    UPDATE call_bot.contacts AS c
    SET status = 'called',
        last_call_status = v.status
    FROM unnest(p_ids, p_statuses) AS v(id, status)
    WHERE c.id = v.id;
END;
$$;
