-- 1c Post-work /db-audit: lab/003 shipped lab_sends.contact_id with NO
-- ON DELETE action, so move_to_trash (which DELETEs from call_bot.contacts)
-- would raise an FK violation for any contact that has a lab send. SET NULL
-- matches the files.contact_id convention (conduit/001): the send row (and
-- the lab board) survives, only the link is dropped.
ALTER TABLE call_bot.lab_sends
    DROP CONSTRAINT IF EXISTS lab_sends_contact_id_fkey;
ALTER TABLE call_bot.lab_sends
    ADD CONSTRAINT lab_sends_contact_id_fkey
        FOREIGN KEY (contact_id) REFERENCES call_bot.contacts(id)
        ON DELETE SET NULL;
