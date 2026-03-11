-- Add password column to managers table
ALTER TABLE public.managers ADD COLUMN IF NOT EXISTS password text;

-- Length constraint (max 100 chars)
ALTER TABLE public.managers ADD CONSTRAINT managers_password_length
    CHECK (char_length(password) <= 100);
