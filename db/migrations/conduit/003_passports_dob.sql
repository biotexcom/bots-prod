-- Conveyor-1c §4.7: passport data model — contacts.date_of_birth +
-- contact_passports (a LIST per contact; re-issue is not a conflict; the
-- newest row is "current"). Additive only.
ALTER TABLE call_bot.contacts ADD COLUMN IF NOT EXISTS date_of_birth date;
CREATE TABLE IF NOT EXISTS call_bot.contact_passports (
    id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    contact_id        bigint NOT NULL REFERENCES call_bot.contacts(id) ON DELETE CASCADE,
    surname           text NOT NULL,          -- AS PRINTED (verbatim zone)
    given_name        text NOT NULL,
    patronymic        text,
    dob               date,
    passport_no       text NOT NULL,          -- [A-Z]{2}\d{7}; format NOT enforced by CHECK (series unverified)
    doc_type          text NOT NULL,           -- id_card | booklet | international (reader's judgment)
    mrz               text,
    telegram_file_id  text NOT NULL,
    file_id           bigint REFERENCES call_bot.files(id),
    created_at        timestamptz NOT NULL DEFAULT now(),
    created_by        bigint NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_contact_passports_no  ON call_bot.contact_passports (passport_no);
CREATE INDEX IF NOT EXISTS idx_contact_passports_dob ON call_bot.contact_passports (dob);
CREATE INDEX IF NOT EXISTS idx_contact_passports_contact ON call_bot.contact_passports (contact_id);
