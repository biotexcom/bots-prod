-- f8b deliveries map (design §4.8 + parent §4.17-A5): (chat, message) -> what
-- the bot delivered there. No FK (the delivery log outlives cases/sends).
CREATE TABLE IF NOT EXISTS call_bot.delivered_refs (
    chat_id    bigint      NOT NULL,
    message_id bigint      NOT NULL,
    thread_id  bigint,
    kind       text        NOT NULL,
    ref        jsonb       NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (chat_id, message_id)
);
-- the f8c asking-manager resolution scans a thread newest-first
CREATE INDEX IF NOT EXISTS delivered_refs_thread_idx
    ON call_bot.delivered_refs (chat_id, thread_id, created_at DESC);
