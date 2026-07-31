-- The four «one decision per girl's life» unique indexes are DROPPED (owner
-- 2026-07-30). Reality contradicts them: a girl enters Потенциальные, falls
-- through, returns to обзвон, is called again and enters again. Their real job —
-- refusing a stale-button double-tap — moves into the service layer as a domain
-- check ("has this terminal event already happened AFTER the girl's LAST
-- added_to_pipeline?"), which a unique index cannot express.
DROP INDEX IF EXISTS call_bot.idx_unique_contact_joined_program;
DROP INDEX IF EXISTS call_bot.idx_unique_contact_archived;
DROP INDEX IF EXISTS call_bot.idx_unique_contact_not_joined_program;
DROP INDEX IF EXISTS call_bot.idx_unique_contact_returned_to_queue;
