-- 1c Post-work /db-audit (database.md #1 — index all WHERE/FK columns):
-- 1. The identity-search DOB arm does `contacts.date_of_birth = $x` on every
--    passport read; the column shipped in conduit/003 without an index.
--    Partial — the column is NULL for the vast majority of contacts.
-- 2. contact_passports.file_id is an FK (→ call_bot.files) with no index.
CREATE INDEX IF NOT EXISTS idx_contacts_date_of_birth
    ON call_bot.contacts (date_of_birth)
    WHERE date_of_birth IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_contact_passports_file
    ON call_bot.contact_passports (file_id);
