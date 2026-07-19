-- f8c row 24: the outcome reply is POSTED as a reply to the FILE message;
-- the poller needs the file's message id after a restart. Additive; legacy
-- NULL rows post without a reply anchor.
ALTER TABLE call_bot.lab_intake_queue
    ADD COLUMN source_message_id bigint;
