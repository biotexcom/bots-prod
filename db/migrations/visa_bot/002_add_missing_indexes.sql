-- Missing FK indexes (CASCADE performance)
CREATE INDEX IF NOT EXISTS idx_stays_passport_id
    ON visa_bot.stays(passport_id);

CREATE INDEX IF NOT EXISTS idx_extensions_passport_id
    ON visa_bot.extensions(passport_id);

CREATE INDEX IF NOT EXISTS idx_post_birth_records_program_id
    ON visa_bot.post_birth_records(program_id);

-- Query index for duplicate detection (find_by_number)
CREATE INDEX IF NOT EXISTS idx_passports_passport_number
    ON visa_bot.passports(passport_number);
