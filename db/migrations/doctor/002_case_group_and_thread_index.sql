-- ф5а §4.9 (D4): the group a case was ROUTED under — written at creation, the
-- routing truth for a doctor holding duties in TWO groups. Nullable + reader
-- fallback (backwards-read, database.md §19). Backfill from the doctor's duty
-- row — unambiguous in today's one-group-per-doctor world.
ALTER TABLE call_bot.doctor_cases
    ADD COLUMN group_db_id bigint REFERENCES call_bot.doctor_groups(id);

UPDATE call_bot.doctor_cases c
SET group_db_id = d.group_id
FROM call_bot.doctor_duties d
WHERE d.doctor_id = c.doctor_id
  AND c.group_db_id IS NULL;

-- by_thread is a per-message hot path with no serving index (carried finding 4).
CREATE INDEX idx_doctor_cases_topic_thread
    ON call_bot.doctor_cases (topic_thread_id);
