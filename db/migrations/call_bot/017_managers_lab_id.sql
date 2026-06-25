-- Lab scoping (design §8): bind a `laboratory` operator to ONE lab. Nullable add
-- → backwards-read compatible (database.md #19); staff columns stay NULL for him.
-- Multi-lab ready: a 2nd lab = a config row (libs/lab_registry) + a manager row.
ALTER TABLE call_bot.managers ADD COLUMN IF NOT EXISTS lab_id bigint;

CREATE INDEX IF NOT EXISTS idx_managers_lab_id
    ON call_bot.managers (lab_id)
    WHERE lab_id IS NOT NULL;
