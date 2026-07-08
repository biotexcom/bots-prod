-- fix-2b §4.4 (deploy 2 of database.md §19): code stopped READING
-- board_topic_id / general_topic_id in 1c3a6229 (deploy 1) — the board and
-- the girl-less Q&A live in the built-in General topic (thread 1) since
-- fix-2a. Safe: deployed prod predates lab_partners entirely (big-bang
-- unshipped). DDL proven on a live PG 2026-07-08 (rolled back).
ALTER TABLE call_bot.lab_partners
    DROP COLUMN IF EXISTS board_topic_id,
    DROP COLUMN IF EXISTS general_topic_id;
