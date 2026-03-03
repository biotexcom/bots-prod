-- Drop old CHECK first (it blocks 'manager' value)
ALTER TABLE public.managers DROP CONSTRAINT IF EXISTS managers_role_check;

-- Revert incorrect 'manager' → 'trainee' migration
UPDATE public.managers SET role = 'manager' WHERE role = 'trainee';

-- Add CHECK with all 4 roles
ALTER TABLE public.managers ADD CONSTRAINT managers_role_check
    CHECK (role IN ('owner', 'manager', 'trainee', 'accountant'));
