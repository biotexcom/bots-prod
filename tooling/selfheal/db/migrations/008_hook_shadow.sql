-- selfheal-hook-shadow §4.9: a repair whose candidate is LIVE on the shadow
-- ladder is neither launchable nor fixed — not `open` (the queue would relaunch
-- it), not `fixed` (nothing is repaired until the enforce swap), not `waiting`
-- (nothing is parked). It gets its own honest in-between status.
ALTER TABLE repairs DROP CONSTRAINT chk_repairs_status;
ALTER TABLE repairs ADD CONSTRAINT chk_repairs_status CHECK (status IN
    ('open', 'fixed', 'reverted', 'waiting', 'proposal', 'closed', 'decoy',
     'shadowing'));
