-- Phase 37: Replace Russian cesarean_count value with Uzbek Latin
-- DB is empty (0 contacts), no data migration needed

ALTER TABLE call_bot.contacts
    DROP CONSTRAINT IF EXISTS contacts_cesarean_count_check;

ALTER TABLE call_bot.contacts
    ADD CONSTRAINT contacts_cesarean_count_check
    CHECK (cesarean_count IS NULL OR cesarean_count IN ('0', '1', '2', 'ko''proq'));
