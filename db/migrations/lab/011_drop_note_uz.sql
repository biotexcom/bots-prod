-- fix-3 §4.2 (owner: «Записка лаборатории — её надо вообще удалить … чтобы не
-- было упоминания вообще»). The manager writes to the lab in her topic; a
-- send-time note was a second, unanswerable channel. Nothing is deployed, so
-- the column goes in one step (database.md §19's precondition).
ALTER TABLE call_bot.lab_sends DROP COLUMN IF EXISTS note_uz;
