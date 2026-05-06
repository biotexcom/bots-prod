ALTER TABLE call_bot.contacts
  ADD COLUMN IF NOT EXISTS program_type text
  CHECK (program_type IS NULL OR program_type IN ('surrogate', 'surrogate_donor'));

CREATE INDEX IF NOT EXISTS idx_contacts_program_type
  ON call_bot.contacts (program_type)
  WHERE program_type IS NOT NULL;
