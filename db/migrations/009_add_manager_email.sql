-- Add email column to managers table
ALTER TABLE public.managers ADD COLUMN IF NOT EXISTS email text;
