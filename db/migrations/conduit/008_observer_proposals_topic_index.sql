-- f7 post-work db-audit: open_relays / recent_confirmed_relays filter by
-- (chat_id, thread_id) WITHOUT `fate IS NULL`, so the partial pending index
-- (007) cannot serve them; the table is append-only analytics and grows
-- unboundedly while these queries run on every first topic turn.
CREATE INDEX IF NOT EXISTS idx_observer_proposals_topic
  ON call_bot.observer_proposals (chat_id, thread_id);
