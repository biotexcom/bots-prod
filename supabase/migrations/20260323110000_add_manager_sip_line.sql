-- Add per-trainee SIP line to managers table
ALTER TABLE public.managers ADD COLUMN IF NOT EXISTS sip_line text;

ALTER TABLE public.managers ADD CONSTRAINT managers_sip_line_format
    CHECK (sip_line IS NULL OR (sip_line ~ '^\d{3,10}$'));
