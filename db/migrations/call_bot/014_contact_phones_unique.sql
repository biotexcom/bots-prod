-- 014_contact_phones_unique.sql
-- One number (keyed on its DIGITS) appears at most once per contact.
-- Storage stays MIXED-format ("+998…" from the form, "998…" from ad-intake),
-- so dedup and the unique index both key on regexp_replace(phone,'\D','','g').
-- Three statements, one transaction (the runner wraps each file):
--   (a) clean existing duplicate rows by digit-group merge (must precede (b));
--   (b) digit-keyed UNIQUE index (makes a future bad write impossible);
--   (c) CREATE OR REPLACE replace_contact_phones with digit de-dup before insert
--       (must land WITH (b), else a duplicate array would hit the constraint and
--       abort the whole card save — turning a silent dup into a hard failure).
-- Never edit applied 001 — this later CREATE OR REPLACE wins. Idempotent.
SET search_path = call_bot, public;

-- (a) Clean existing duplicates: collapse each (contact_id, digits) group to one
-- row (the lowest id), OR-ing the booleans and keeping the first non-null
-- telegram_username, then delete the rest.
WITH grouped AS (
    SELECT contact_id,
           regexp_replace(phone, '\D', '', 'g') AS digits,
           min(id)               AS keep_id,
           bool_or(is_primary)   AS is_primary,
           bool_or(has_telegram) AS has_telegram,
           bool_or(has_whatsapp) AS has_whatsapp,
           (array_agg(telegram_username)
              FILTER (WHERE telegram_username IS NOT NULL))[1] AS username
    FROM call_bot.contact_phones
    GROUP BY contact_id, regexp_replace(phone, '\D', '', 'g')
    HAVING count(*) > 1
)
UPDATE call_bot.contact_phones cp
SET is_primary = g.is_primary,
    has_telegram = g.has_telegram,
    has_whatsapp = g.has_whatsapp,
    telegram_username = COALESCE(cp.telegram_username, g.username)
FROM grouped g WHERE cp.id = g.keep_id;

DELETE FROM call_bot.contact_phones cp USING (
    SELECT id, min(id) OVER (
        PARTITION BY contact_id, regexp_replace(phone, '\D', '', 'g')) AS keep_id
    FROM call_bot.contact_phones
) x WHERE cp.id = x.id AND x.id <> x.keep_id;

-- (b) Digit-keyed UNIQUE index — one number per contact, format-agnostic.
CREATE UNIQUE INDEX IF NOT EXISTS uq_contact_phones_contact_digits
    ON call_bot.contact_phones (contact_id, (regexp_replace(phone, '\D', '', 'g')));

-- (c) Re-create the sole writer with digit de-dup before insert.
CREATE OR REPLACE FUNCTION call_bot.replace_contact_phones(
    p_contact_id bigint,
    p_phones jsonb
) RETURNS SETOF call_bot.contact_phones
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
BEGIN
    DELETE FROM call_bot.contact_phones WHERE contact_id = p_contact_id;

    RETURN QUERY
    WITH input AS (
        SELECT (p->>'phone')::text AS phone,
               regexp_replace((p->>'phone')::text, '\D', '', 'g') AS digits,
               COALESCE(p->>'country_code', 'UZ') AS country_code,
               COALESCE((p->>'is_primary')::boolean, false) AS is_primary,
               COALESCE((p->>'has_telegram')::boolean, false) AS has_telegram,
               p->>'telegram_username' AS telegram_username,
               COALESCE((p->>'has_whatsapp')::boolean, false) AS has_whatsapp,
               ord
        FROM jsonb_array_elements(p_phones) WITH ORDINALITY AS t(p, ord)
    ), merged AS (
        SELECT (array_agg(phone ORDER BY ord))[1] AS phone,
               (array_agg(country_code ORDER BY ord))[1] AS country_code,
               bool_or(is_primary) AS is_primary,
               bool_or(has_telegram) AS has_telegram,
               (array_agg(telegram_username ORDER BY ord)
                    FILTER (WHERE telegram_username IS NOT NULL))[1]
                    AS telegram_username,
               bool_or(has_whatsapp) AS has_whatsapp,
               min(ord) AS ord
        FROM input
        GROUP BY digits
    )
    INSERT INTO call_bot.contact_phones (
        contact_id, phone, country_code, is_primary,
        has_telegram, telegram_username, has_whatsapp
    )
    SELECT p_contact_id, phone, country_code, is_primary,
           has_telegram, telegram_username, has_whatsapp
    FROM merged
    ORDER BY ord
    RETURNING *;
END;
$$;
