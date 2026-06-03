-- 013_has_uz_phone.sql
-- Phase B (dialability): a contact is dialable ONLY if it has >=1 Uzbek mobile.
-- has_uz_phone is a DERIVED boolean the app recomputes on every phone write.
-- This migration adds the column, backfills it, and gates BOTH batch-assign
-- functions so a foreign-only contact never enters the обзвон batch.
-- Backwards-read safe: new column, old code ignores it.

ALTER TABLE call_bot.contacts
    ADD COLUMN IF NOT EXISTS has_uz_phone boolean NOT NULL DEFAULT false;

-- Backfill. Phones are stored WITH or WITHOUT a leading '+' (form keeps '+',
-- ad-intake strips it), so tolerate both: optional '+', 998, then 9 digits.
UPDATE call_bot.contacts c
SET has_uz_phone = EXISTS (
    SELECT 1 FROM call_bot.contact_phones cp
    WHERE cp.contact_id = c.id
      AND cp.phone ~ '^\+?998[0-9]{9}$'
);

-- Gate assign_batch (recycle path) — add `has_uz_phone = true`.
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
        AND has_uz_phone = true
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

-- Gate assign_priority_batch (fresh ad-lead path) — add `has_uz_phone = true`.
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
          AND has_uz_phone = true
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
    SELECT * FROM updated ORDER BY id DESC;
END;
$$;
