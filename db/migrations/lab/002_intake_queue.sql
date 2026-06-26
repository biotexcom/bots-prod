-- LAB2 — intake retry queue. When Claude is down (server overloaded / timeout /
-- rate limit / the $200/mo credit exhausted) a dropped file is accepted by
-- file_id and parked here; the APScheduler poller claims due rows
-- (FOR UPDATE SKIP LOCKED) and re-runs the operator. Bytes are NEVER stored —
-- only file_id; the poller re-downloads on retry.

CREATE TABLE IF NOT EXISTS call_bot.lab_intake_queue (
    id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    send_id           bigint  NOT NULL REFERENCES call_bot.lab_sends(id) ON DELETE CASCADE,
    file_id           text    NOT NULL,
    file_kind         text    NOT NULL,
    thread_id         bigint  NOT NULL,
    reply_message_id  bigint  NOT NULL,
    attempts          integer NOT NULL DEFAULT 0,
    next_attempt_at   timestamptz NOT NULL DEFAULT now(),
    -- error category (transient | credit_limit) — drives the retry interval the
    -- poller picks back up (Task 16); re-derived from a fresh failure otherwise.
    category          text    NOT NULL DEFAULT 'transient',
    status            text    NOT NULL DEFAULT 'queued',
    created_at        timestamptz NOT NULL DEFAULT now()
);

-- the poller's claim query: due rows only (partial), ordered by next_attempt_at
CREATE INDEX IF NOT EXISTS lab_intake_queue_due
    ON call_bot.lab_intake_queue (next_attempt_at)
    WHERE status = 'queued';
CREATE INDEX IF NOT EXISTS lab_intake_queue_send
    ON call_bot.lab_intake_queue (send_id);
