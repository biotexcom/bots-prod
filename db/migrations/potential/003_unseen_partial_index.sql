-- 1г §D-4.8 (review finding F5): the unseen counter reads only the two message event
-- types — a thin partial slice, so list/tab aggregates never scan full histories.
CREATE INDEX IF NOT EXISTS idx_candidate_events_partner_msgs
    ON call_bot.candidate_events (contact_id, id DESC)
    WHERE event_type IN ('lab_message', 'partner_messages_seen');
