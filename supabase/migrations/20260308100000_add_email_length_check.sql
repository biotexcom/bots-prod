ALTER TABLE public.managers
    ADD CONSTRAINT managers_email_length
    CHECK (email IS NULL OR char_length(email) <= 255);
