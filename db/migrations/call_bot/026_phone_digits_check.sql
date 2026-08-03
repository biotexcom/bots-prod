-- lab-one §4.22 — phones are stored as DIGITS ONLY, forever (owner 2026-08-03:
-- «да, оставляем цифры»).
--
-- Why the order below is load-bearing (Clarify C4). Migration 014's own header
-- records MIXED-format storage: "+998…" from the form, "998…" from ad-intake.
-- The Mini App still composes dial + digits (webapp/src/i18n.js), and
-- `normalize_phones` validates without rewriting, so the RAW typed string
-- reaches the RPC. A bare CHECK added first would therefore turn the very next
-- manager card-save into a hard INSERT failure — exactly the trap 014(c)'s
-- comment warns about. So: teach the SOLE WRITER first, clean the data second,
-- add the wall third.
--
-- Collision-safety of the data fix is by construction: the shipped UNIQUE index
-- `uq_contact_phones_contact_digits` (014b) already keys on the DIGITS, so
-- collapsing "+998X" → "998X" cannot create a new duplicate.
--
-- `idx_contact_phones_digits` / `idx_contact_phones_trash_digits` (025) become
-- identity expressions once every row is digits. They are NOT dropped here:
-- they are deployed, harmless, and independently revertible.
--
-- `move_to_trash` needs no change: its INSERT copies `phone` straight from
-- `contact_phones`, which this migration constrains — so the trash copy is
-- digits by construction. Only the historic trash rows need the data fix below.

-- (a) The SOLE writer normalizes on insert. Everything else in this function is
--     byte-identical to 014(c) — only the inserted `phone` expression changes.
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
        SELECT (array_agg(digits ORDER BY ord))[1] AS phone,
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

-- (b) Data fix — every historic row, live and trash.
UPDATE call_bot.contact_phones
   SET phone = regexp_replace(phone, '\D', '', 'g')
 WHERE phone ~ '\D';

UPDATE call_bot.contact_phones_trash
   SET phone = regexp_replace(phone, '\D', '', 'g')
 WHERE phone ~ '\D';

-- A row whose digits are EMPTY (a phone that was pure punctuation) cannot
-- satisfy the wall and is not a phone number — drop it rather than fail the
-- migration on it.
DELETE FROM call_bot.contact_phones WHERE phone = '';
DELETE FROM call_bot.contact_phones_trash WHERE phone = '';

-- (c) The wall. NOT VALID first so the ADD takes no full-table lock, then
--     VALIDATE — which by now can only pass, since (b) just cleaned the table.
ALTER TABLE call_bot.contact_phones
  ADD CONSTRAINT contact_phones_digits_only CHECK (phone ~ '^[0-9]+$') NOT VALID;
ALTER TABLE call_bot.contact_phones
  VALIDATE CONSTRAINT contact_phones_digits_only;

ALTER TABLE call_bot.contact_phones_trash
  ADD CONSTRAINT contact_phones_trash_digits_only CHECK (phone ~ '^[0-9]+$') NOT VALID;
ALTER TABLE call_bot.contact_phones_trash
  VALIDATE CONSTRAINT contact_phones_trash_digits_only;
