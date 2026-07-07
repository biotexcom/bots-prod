-- fix-2 §4.11б J1: an attempt-0 row is now born 'processing' (in-flight) with
-- next_attempt_at = now + PROCESSING_DEADLINE_S (900 s), instead of 'queued' due
-- in JOURNAL_GRACE_S. The poller's claim predicate widens to reclaim a CRASHED
-- in-flight row after its deadline (a live one stays invisible until then), so
-- the partial index must match the new predicate.
DROP INDEX IF EXISTS call_bot.lab_intake_queue_due;
CREATE INDEX IF NOT EXISTS lab_intake_queue_due
    ON call_bot.lab_intake_queue (next_attempt_at)
    WHERE status IN ('queued', 'processing');
