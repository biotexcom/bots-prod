-- vision-speed §4.4: the passport's own expiry date, read by the eye.
-- Additive and nullable on purpose: every existing row means "unknown", and an
-- expired passport WARNS the manager — it never blocks a send (owner
-- 2026-07-31). Backwards-read safe (database.md §19): the deployed code
-- ignores an unknown column.
ALTER TABLE call_bot.contact_passports
    ADD COLUMN IF NOT EXISTS expiry_date date;
