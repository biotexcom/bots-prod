-- 1г §D-4.17: a trashed girl's passports stay searchable — the
-- return-from-trash duplicate is the identity layer's main catch.
ALTER TABLE call_bot.contact_passports
    ALTER COLUMN contact_id DROP NOT NULL;
ALTER TABLE call_bot.contact_passports
    DROP CONSTRAINT IF EXISTS contact_passports_contact_id_fkey;
ALTER TABLE call_bot.contact_passports
    ADD CONSTRAINT contact_passports_contact_id_fkey
        FOREIGN KEY (contact_id) REFERENCES call_bot.contacts(id)
        ON DELETE SET NULL;
ALTER TABLE call_bot.contact_passports
    ADD COLUMN IF NOT EXISTS original_contact_id bigint;
UPDATE call_bot.contact_passports
    SET original_contact_id = contact_id
    WHERE original_contact_id IS NULL;
CREATE INDEX IF NOT EXISTS idx_contact_passports_original
    ON call_bot.contact_passports (original_contact_id);
