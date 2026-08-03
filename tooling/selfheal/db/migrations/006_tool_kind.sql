-- The machine's own auxiliary tooling joins the estate registry (owner
-- 2026-08-03): repairs 19/23 were unlaunchable — tooling/** had no artifact
-- home, so no write lease could ever cover check.sh or size_ratchet.py.
-- tooling/selfheal/** stays OUT on purpose (excluded by the seeder, not by
-- this constraint): the machine must never repair its own engine or judges
-- (verify-the-verifier — the chain ends outside the machine).

ALTER TABLE artifacts DROP CONSTRAINT artifacts_kind_check;
ALTER TABLE artifacts ADD CONSTRAINT artifacts_kind_check CHECK (kind IN
    ('brain', 'rule', 'skill', 'command', 'hook', 'package', 'memory', 'tool'));
