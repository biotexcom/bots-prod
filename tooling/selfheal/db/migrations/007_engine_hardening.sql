-- selfheal-engine-hardening §4.4/§4.11: the heartbeat pair the startup
-- janitor reaps by, plus the two widened closed sets (a DEFERRED run and an
-- environment-death fuse). CHECKs are REBUILT, never edited (database.md §18).
ALTER TABLE runs ADD COLUMN heartbeat_at timestamptz;
ALTER TABLE runs ADD COLUMN pid integer;

ALTER TABLE runs DROP CONSTRAINT runs_status_check;
ALTER TABLE runs ADD CONSTRAINT runs_status_check CHECK (status IN
    ('running', 'completed', 'failed', 'timeout', 'budget_stop', 'deferred'));

ALTER TABLE runs DROP CONSTRAINT runs_limit_hit_check;
ALTER TABLE runs ADD CONSTRAINT runs_limit_hit_check CHECK (limit_hit IN
    ('time', 'budget', 'attempts', 'env'));
