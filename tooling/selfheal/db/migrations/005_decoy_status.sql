-- Decoys get their own terminal status (owner 2026-08-03; universal fix for
-- repair 264): planted decoys used to be stamped status='reverted', so every
-- revert counter — the breaker's >=3-in-7-days trigger, the retro's veto-class
-- demotions — silently counted training dummies as real failures. With a
-- dedicated status, 'reverted' means a REAL revert everywhere, and no consumer
-- ever needs a decoy filter.

ALTER TABLE repairs DROP CONSTRAINT chk_repairs_status;
ALTER TABLE repairs ADD CONSTRAINT chk_repairs_status CHECK (status IN
    ('open', 'fixed', 'reverted', 'waiting', 'proposal', 'closed', 'decoy'));

-- The five existing training rows (all caught decoys) move to the new status.
UPDATE repairs SET status = 'decoy', updated_at = now()
WHERE meta ->> 'decoy' = 'true' AND status = 'reverted';

-- The lock: a decoy row can never sit in 'reverted' again — the data itself
-- refuses the lie, independent of any code path.
ALTER TABLE repairs ADD CONSTRAINT chk_decoy_never_reverted CHECK (
    NOT (status = 'reverted' AND meta ? 'decoy'));
