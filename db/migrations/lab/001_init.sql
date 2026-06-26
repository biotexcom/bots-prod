-- LAB1 — medtrack lab side. One row per "girl sent to analyses" (lab_sends) plus
-- an append-only event log (lab_events). Tables live in the call_bot schema like
-- candidate_events; the new "lab" migration namespace tracks them separately.

CREATE TABLE IF NOT EXISTS call_bot.lab_sends (
    id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    lab_id            bigint      NOT NULL,
    program           text        NOT NULL,
    passport_file_id  text        NOT NULL,
    status            text        NOT NULL DEFAULT 'announced',
    board_message_id  bigint,
    topic_thread_id   bigint,
    snapshot          jsonb       NOT NULL DEFAULT '{}'::jsonb,
    created_at        timestamptz NOT NULL DEFAULT now(),
    last_activity_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_lab_sends_lab    ON call_bot.lab_sends (lab_id);
CREATE INDEX IF NOT EXISTS idx_lab_sends_status ON call_bot.lab_sends (status);
-- sweep: equality (status) first, range (last_activity_at) last; partial on live topics
CREATE INDEX IF NOT EXISTS idx_lab_sends_sweep
    ON call_bot.lab_sends (status, last_activity_at)
    WHERE topic_thread_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS call_bot.lab_events (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    send_id     bigint      NOT NULL REFERENCES call_bot.lab_sends(id) ON DELETE CASCADE,
    event_type  text        NOT NULL,
    payload     jsonb       NOT NULL DEFAULT '{}'::jsonb,
    created_at  timestamptz NOT NULL DEFAULT now(),
    created_by  bigint
);
CREATE INDEX IF NOT EXISTS idx_lab_events_send ON call_bot.lab_events (send_id, created_at);
CREATE INDEX IF NOT EXISTS idx_lab_events_type ON call_bot.lab_events (event_type);
