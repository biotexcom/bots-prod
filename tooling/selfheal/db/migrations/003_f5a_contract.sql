-- selfheal 003 (f5a CONTRACT): normalize any leftovers, then bind the laws.
-- Safe on ANY state — including a restored dump that never saw the f5a pass.
UPDATE repairs
   SET status = 'closed',
       close_label = 'obsolete',
       close_reason = 'auto-migrated by 003: consumed by a retro before the '
                      'f5a lifecycle; the original outcome was never recorded',
       updated_at = now()
 WHERE status = 'owner_reviewed';

UPDATE repairs
   SET status = 'proposal', updated_at = now()
 WHERE status = 'open'
   AND (action IS NULL OR action = '' OR artifact_id IS NULL
        OR probe IS NULL
        OR (probe NOT LIKE 'cmd: %' AND probe NOT LIKE 'text: %'));

UPDATE repairs
   SET close_label = coalesce(close_label, 'obsolete'),
       close_reason = coalesce(nullif(close_reason, ''),
                               'auto-migrated by 003: no reason recorded')
 WHERE status = 'closed';

-- `action` is the PRESCRIPTION, so a pre-f5a fixed row's fixer summary belongs
-- in result_summary (moved here from the one-time pass — plan amendment
-- 2026-07-28: idempotent, and correct on a restored dump too).
UPDATE repairs
   SET result_summary = action, action = NULL
 WHERE status = 'fixed' AND action IS NOT NULL AND result_summary IS NULL;

ALTER TABLE repairs DROP CONSTRAINT chk_repairs_status;
ALTER TABLE repairs ADD CONSTRAINT chk_repairs_status CHECK (status IN
    ('open', 'fixed', 'reverted', 'waiting', 'proposal', 'closed'));

ALTER TABLE repairs ADD CONSTRAINT chk_open_launchable CHECK (
    status <> 'open' OR (
        action IS NOT NULL AND action <> ''
        AND artifact_id IS NOT NULL
        AND (probe LIKE 'cmd: %' OR probe LIKE 'text: %')));

ALTER TABLE repairs ADD CONSTRAINT chk_closed_reasoned CHECK (
    status <> 'closed' OR (
        close_label IN ('became_task', 'rejected', 'obsolete')
        AND close_reason IS NOT NULL AND close_reason <> ''));
