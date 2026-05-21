-- S40 Bug 5: set_program_type should upsert (overwrite), not set-once.
-- S36 spec line 122: "Re-selection: program_type overwritten."
CREATE OR REPLACE FUNCTION call_bot.set_program_type(
  p_contact_id bigint, p_program_type text
) RETURNS boolean LANGUAGE plpgsql AS $$
BEGIN
  IF p_program_type NOT IN ('surrogate', 'surrogate_donor') THEN
    RAISE EXCEPTION 'invalid program_type: %', p_program_type
      USING ERRCODE = 'check_violation';
  END IF;
  UPDATE call_bot.contacts
  SET program_type = p_program_type
  WHERE id = p_contact_id
    AND (program_type IS NULL OR program_type != p_program_type);
  RETURN FOUND;
END; $$;
