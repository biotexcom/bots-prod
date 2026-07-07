-- db/migrations/lab/005_queue_reply_nullable.sql
-- fix-1 Change C/D: the queue row is now INSERTed BEFORE the placeholder posts
-- (journal-first), so the reply anchor starts NULL and is filled in when the
-- placeholder message id is known. Metadata-only ALTER — no table rewrite.
ALTER TABLE call_bot.lab_intake_queue
    ALTER COLUMN reply_message_id DROP NOT NULL;
