-- ф5а §4.9 (D4): lab_sends.by_thread runs per group message; the partial
-- (status, last_activity_at) sweep index cannot serve WHERE topic_thread_id=$1
-- (carried finding 4).
CREATE INDEX IF NOT EXISTS idx_lab_sends_topic_thread
    ON call_bot.lab_sends (topic_thread_id);
