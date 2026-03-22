-- 004_cesarean_count.sql
-- Convert has_cesarean (boolean) → cesarean_count (text)
-- Values: '0', '1', '2', 'больше', NULL

BEGIN;

-- 1. Add new column
ALTER TABLE call_bot.contacts ADD COLUMN cesarean_count text;

-- 2. Migrate data: true → '1', false → '0', NULL → NULL
UPDATE call_bot.contacts
SET cesarean_count = CASE
    WHEN has_cesarean = true THEN '1'
    WHEN has_cesarean = false THEN '0'
    ELSE NULL
END;

-- 3. Drop old column
ALTER TABLE call_bot.contacts DROP COLUMN has_cesarean;

COMMIT;
