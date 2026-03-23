-- Add real_name column to managers table (OCR-extracted passport name)
ALTER TABLE public.managers ADD COLUMN IF NOT EXISTS real_name text;
