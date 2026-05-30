-- 011: index for the AD3 archive-history card lookup (by phone).
-- The card joins this contact's live phones to contact_phones_trash by phone;
-- without this index that join scans the trash phone table on every card open.
SET search_path = call_bot, public;

CREATE INDEX IF NOT EXISTS idx_contact_phones_trash_phone
    ON call_bot.contact_phones_trash (phone);
