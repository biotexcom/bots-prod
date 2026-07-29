-- selfheal 004 (f5a post-work): a CHECK passes on NULL (three-valued logic),
-- so an open row with a NULL probe and a closed row with a NULL close_label
-- slipped through 003's laws. Re-bind both with explicit NOT NULL arms.
-- Safe on any 003-normalized state: 003 demoted every probe-less open row to
-- proposal and coalesced every closed row's label, so validation passes.
ALTER TABLE repairs DROP CONSTRAINT chk_open_launchable;
ALTER TABLE repairs ADD CONSTRAINT chk_open_launchable CHECK (
    status <> 'open' OR (
        action IS NOT NULL AND action <> ''
        AND artifact_id IS NOT NULL
        AND probe IS NOT NULL
        AND (probe LIKE 'cmd: %' OR probe LIKE 'text: %')));

ALTER TABLE repairs DROP CONSTRAINT chk_closed_reasoned;
ALTER TABLE repairs ADD CONSTRAINT chk_closed_reasoned CHECK (
    status <> 'closed' OR (
        close_label IS NOT NULL
        AND close_label IN ('became_task', 'rejected', 'obsolete')
        AND close_reason IS NOT NULL AND close_reason <> ''));
