-- 008: which managers receive fresh ad leads (Pool A for round-robin).
-- NOT NULL DEFAULT false → existing rows get false; backward-read safe.
SET search_path = call_bot, public;

ALTER TABLE call_bot.managers
    ADD COLUMN IF NOT EXISTS receives_ad_leads boolean NOT NULL DEFAULT false;
