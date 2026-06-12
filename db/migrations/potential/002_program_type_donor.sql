-- Phase smart-normalizer Part B (B1): third program type 'donor'.
-- Widening only — old deployed code never writes 'donor', so reads stay
-- compatible (database.md §19); single deploy is safe.
ALTER TABLE call_bot.contacts
    DROP CONSTRAINT IF EXISTS contacts_program_type_check;
ALTER TABLE call_bot.contacts
    ADD CONSTRAINT contacts_program_type_check
    CHECK (program_type IS NULL
           OR program_type IN ('surrogate', 'surrogate_donor', 'donor'));

-- P1: the RPC re-validates values itself — re-create with 'donor' allowed.
CREATE OR REPLACE FUNCTION call_bot.set_program_type(
    p_contact_id bigint,
    p_program_type text
) RETURNS boolean LANGUAGE plpgsql AS $$
BEGIN
    IF p_program_type NOT IN ('surrogate', 'surrogate_donor', 'donor') THEN
        RAISE EXCEPTION 'invalid program_type: %', p_program_type
            USING ERRCODE = 'check_violation';
    END IF;
    UPDATE call_bot.contacts
    SET program_type = p_program_type
    WHERE id = p_contact_id
        AND (program_type IS NULL OR program_type != p_program_type);
    RETURN FOUND;
END; $$;
