-- Backing indexes for the digit-keyed phone lookups (obzvon-add-dedup change 3).
-- NON-unique on purpose: the GLOBAL unique index is a separate, independently
-- revertible change (owner 2026-07-30). Byte-identical on master and main.
SET search_path = call_bot, public;

CREATE INDEX IF NOT EXISTS idx_contact_phones_digits
    ON call_bot.contact_phones ((regexp_replace(phone, '\D', '', 'g')));

CREATE INDEX IF NOT EXISTS idx_contact_phones_trash_digits
    ON call_bot.contact_phones_trash ((regexp_replace(phone, '\D', '', 'g')));
