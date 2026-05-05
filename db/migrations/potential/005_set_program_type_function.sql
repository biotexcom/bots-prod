-- Phase S15b: set-once enforcement for contacts.program_type.
-- The function performs UPDATE … WHERE program_type IS NULL, so a second call
-- with a different value is a no-op (FOUND=false). Keeps Python source code
-- free of `UPDATE … SET program_type` literals (DL-S15-2 regex compliance).
CREATE OR REPLACE FUNCTION call_bot.set_program_type(
  p_contact_id   bigint,
  p_program_type text
) RETURNS boolean
LANGUAGE plpgsql AS $$
BEGIN
  IF p_program_type NOT IN ('surrogate', 'surrogate_donor') THEN
    RAISE EXCEPTION 'invalid program_type: %', p_program_type
      USING ERRCODE = 'check_violation';
  END IF;

  UPDATE call_bot.contacts
  SET program_type = p_program_type
  WHERE id = p_contact_id
    AND program_type IS NULL;

  RETURN FOUND;
END;
$$;
