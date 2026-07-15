-- ф5а post-work (db-audit): group_db_id is an FK (→ doctor_groups.id) and
-- Postgres does not auto-index FK columns (database.md §1); every other FK on
-- this table is indexed — keep the convention so a doctor_groups delete/update
-- never seq-scans doctor_cases.
CREATE INDEX IF NOT EXISTS idx_doctor_cases_group_db_id
    ON call_bot.doctor_cases (group_db_id);
