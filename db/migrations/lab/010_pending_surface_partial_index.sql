-- F2-29 watchman sweep: sends whose board card never posted
-- (`pending_surface_sends`: WHERE board_message_id IS NULL AND created_at <= $1).
-- Partial index — the pending set is ~empty in steady state; mirrors
-- idx_lab_sends_sweep's partial pattern (001_init.sql).
CREATE INDEX IF NOT EXISTS idx_lab_sends_pending_surface
    ON call_bot.lab_sends (created_at)
    WHERE board_message_id IS NULL;
