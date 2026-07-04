-- Conveyor-1c §4.10: the producer's dispatch links a send to its contact and
-- carries the appointment date + the manager's note for the lab. Additive.
ALTER TABLE call_bot.lab_sends
    ADD COLUMN IF NOT EXISTS contact_id bigint REFERENCES call_bot.contacts(id),
    ADD COLUMN IF NOT EXISTS appointment_date date,
    ADD COLUMN IF NOT EXISTS note_uz text;
CREATE INDEX IF NOT EXISTS idx_lab_sends_contact ON call_bot.lab_sends (contact_id);
