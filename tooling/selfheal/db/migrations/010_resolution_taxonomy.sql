-- Resolution taxonomy (owner 2026-08-20): outcome and actor are TWO axes,
-- never one field doing both jobs — the convergent shape of Jira
-- (status vs Resolution), Bugzilla (RESOLUTION + who in bugs_activity),
-- GitHub (state_reason + ClosedEvent.actor) and PagerDuty (resolved_by,
-- null when automatic). No tracker anywhere multiplies outcome values by
-- actor type ("Fixed-by-bot" next to "Fixed-by-human" exists nowhere).
--
-- The gap this closes: tooling/selfheal/** is deliberately outside the
-- artifact registry (006: the machine never repairs its own engine), so a
-- hand-fixed engine defect can never reach status='fixed' — and the
-- close_label enum had NO value meaning "really fixed": the five
-- 2026-08-20 hand fixes could only be closed as 'obsolete', a label that
-- lies about what happened.

-- Axis 1 (outcome): one new value. 'fixed_by_hand' = a commit really
-- landed, just not through the machine's own launch->verify pipeline.
-- (Bare 'fixed' would collide with the STATUS of the same name, which
-- means "the machine's own loop completed".) Pure CHECK-widening — the
-- three old labels and every existing row stay valid untouched.
ALTER TABLE repairs DROP CONSTRAINT chk_closed_reasoned;
ALTER TABLE repairs ADD CONSTRAINT chk_closed_reasoned CHECK (
    status <> 'closed' OR (
        close_label IS NOT NULL
        AND close_label IN ('became_task', 'rejected', 'obsolete', 'fixed_by_hand')
        AND close_reason IS NOT NULL
        AND close_reason <> ''));

-- Axis 2 (actor): who resolved it. Nullable = "not recorded" — the
-- pre-010 rows are NOT backfilled by guessing; the value is written only
-- going forward ('machine' by the repair spine and the package
-- auto-update, 'human' by a hand-fix close).
ALTER TABLE repairs ADD COLUMN resolved_by text
    CHECK (resolved_by IS NULL OR resolved_by IN ('machine', 'human'));

-- The correction (not a normal transition): the six 2026-08-20 hand fixes
-- were closed 'obsolete' because no honest label existed. Relabel them and
-- lift each commit sha out of the close_reason prose into the column the
-- machine's own write path would have filled.
UPDATE repairs SET close_label = 'fixed_by_hand', resolved_by = 'human',
    commit_sha = '0e4fea992', updated_at = now() WHERE id = 1239;
UPDATE repairs SET close_label = 'fixed_by_hand', resolved_by = 'human',
    commit_sha = 'f05271780', updated_at = now() WHERE id = 1308;
UPDATE repairs SET close_label = 'fixed_by_hand', resolved_by = 'human',
    commit_sha = 'eb6079149', updated_at = now() WHERE id = 1314;
UPDATE repairs SET close_label = 'fixed_by_hand', resolved_by = 'human',
    commit_sha = '7e631a215', updated_at = now() WHERE id = 1315;
UPDATE repairs SET close_label = 'fixed_by_hand', resolved_by = 'human',
    commit_sha = 'ca0b06820', updated_at = now() WHERE id = 1317;
UPDATE repairs SET close_label = 'fixed_by_hand', resolved_by = 'human',
    commit_sha = '5536802e3', updated_at = now() WHERE id = 1237;
-- The three 1246-1248 rows STAY 'obsolete': they were false positives of
-- the checker, nothing was fixed by anyone — that label is the truth there.
