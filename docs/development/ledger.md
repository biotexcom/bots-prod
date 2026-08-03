# Ledger — primary-and-transition · POST-WORK (2026-08-03)

Session model Fable — matches `agent-models.md` («Post-work (writer ≠ reviewer) → Fable +
ultracode»); ultracode mode was not confirmed on, surfaced to the owner in one line before
work started, standard review fan-out used. This file REPLACES the Execute ledger of the same
phase (that copy lives in `git log` at `205cd9dd1`). Phase range reviewed: `cf4118201..HEAD`
(19 phase commits + two master merges `76491b34a`/`a5e92cc4f`, whose selfheal-only content was
out of review scope). Post-work commits: `120302d8e` (steps 1–5) · `549058022` (step 6) ·
this docs commit (step 9).

## Step ledger
- [x] Step 0: DONE — full `pytest tests/` on the merged state: 8757 passed / 7 skipped /
  1 xfailed (29.67s). Test-diff read of all 19 commits: 6 removed tests, each with a named
  strictly-stronger successor (came-gate → accepted-boundary, fills-guard); 2 changed
  assertions match the hand-off's recorded design decisions. No weakened tests.
  look-back: re-checked every removed test name against its removing commit and its successor
  by name — nothing deleted without a replacement; the two "changed, not green-chased" tests
  the hand-off flagged were read in full.
- [x] Step 1: DONE — ruff clean on all 33 changed .py files; mypy clean after completing the
  `_Staging` fake with `staged_args` (the flagged pre-existing arg-type error in
  `test_mcp_producer_ask_doctor.py:170`); touched module 15/15 green. Fixed in `120302d8e`.
  look-back: re-ran mypy after the fix on the file AND later (step 7) on the whole changed
  set; the sibling fake in `test_mcp_producer_tools.py` was the pattern source, not invention.
- [x] Step 2: DONE — /db-audit: no findings (3 new dispatch queries parameterized, LIMIT 1,
  covered by the `(contact_id, created_at DESC)` index; `lab_repo` diff docstring-only; no
  migrations; SQL-in-service is the file's pre-existing convention). /mock-sync NOT triggered
  (zero new `bot.*` calls / update types — grep evidence). /e2e NOT triggered (zero files
  under `features/`/`handlers/`; changed tool-layer semantics covered by container-level
  integration + the new drift-lock). /perf NOT triggered (no handler/middleware latency path;
  folds pure O(n); dispatch sweep is background). Doc templates TRIGGERED: spec-template gate
  run (all cited symbols re-grepped and real; retired-wording sweep clean — 1 hit is correct
  history), brain-template gate run + the FABLE RE-READ of all three T13 brain files (closes
  the hand-off's model-policy gap); one wording fix `programme`→`program` in `1-observer.md`
  (brain-sync token in `120302d8e`). Interface tokens `program authority: her doctor` and
  `refused:` verified byte-identical and drift-pinned.
  look-back: the e2e/perf non-triggers are grep-evidenced, not asserted; the brain re-read
  compared prose against shipped tool semantics (relay paths, carry-forward, anti-retry),
  not just spelling.
- [x] Step 3: DONE — `tooling/dry/check.sh` GREEN: jscpd 40 pairs, 0 new, 0 healed; size
  ratchet OK; delta read: 0 new symbols, 0 card candidates; hatches: 0 (was 0, +0); probe
  cross-check recorded HIT (`kpi record hit` → runs 63 · hits 19 · misses 2); do-or-drop
  sweep: both `### dry` rows younger than 1 month — kept.
  look-back: the gate's staged regen diffs verified stamp/date-only before riding the commit.
- [x] Step 4: DONE — 2 hypothesis property tests added for `compute_primaries`
  (current-cycle-only law + boundary laws, independent oracle). Manual mutation analysis of
  `_dispatch_one_locked`: 6 mutant classes mapped to killing tests; ONE survivor found
  (dropping the `is_retake` conjunct of C6) → new test
  `test_a_non_retake_round_stays_primary_even_for_a_seen_doctor`, kill-PROVEN (mutant applied
  → RED, reverted → 24 passed). `merge_snapshot_for_program` already property-tested by
  Execute — verified, not duplicated.
  look-back: checked whether the surviving mutant was behaviourally meaningful before writing
  the test (new-cycle round chaining into an old doctor round — real), not a vacuous kill.
- [x] Step 5: DONE — radon avg A(3.49); lizard 11 CCN>10 functions RECORDED-not-fixed
  (reason: the governing judge is ruff's per-function ratchets, green; the phase extracted 4
  helpers to respect them; refactoring 6 pre-existing tool runners is out of Post-work
  scope). vulture: 0; bandit: 0; pip-audit: no known vulnerabilities; gitleaks over
  `539b00956^..HEAD`: 22 commits, no leaks. Added except blocks verified narrow + logged;
  no `Any` added. Pre-mortem: the first-accept sink-failure window is design D1's recorded
  trade-off (re-fires every accept, pages the error topic) — no new risk.
  look-back: complexity advisory carries its reason instead of a silent skip; secret scan ran
  on the phase range, not `main..HEAD`.
- [x] Step 6: DONE — all 6 reviewers dispatched (sonnet, explicit sha list; mutators
  worktree-isolated with `PG_TEST_NS`). Findings triaged one at a time per
  `receiving-code-review`; fixes in `549058022`:
  APPLIED — cycle-reset in `latest_doctor_program_switch` (the fan-out's one real BUG,
  confirmed by my own code read + design §4.7/D4 intent, TDD red→green, 4 new fold tests);
  `_day` malformed-date logging + test; `PrimariesState.__post_init__` invariant guard;
  `_ORDERING_STAMP_KEYS` shared constant; `_already_sent` duty typed; `carried_forward_snapshot`
  extracted beside the model (+docstring sync); simplifier's 3 edits re-applied from its
  report; comment-analyzer's 4 precision fixes; test-analyzer's 2 mutation-verified gap tests
  + the G4 lift-path pin test; DUTY_TO_DOCTOR↔DoctorLinkDuty drift-lock.
  PUSHED BACK — `_carried_stamp` return retype (verbatim copy of an untyped historical
  payload; typing its values would need an unjustified cast); DUTY_TO_DOCTOR key retype
  (relocates the unchecked assertion — answered with the stronger mechanical drift-lock).
  RECORDED — `duty_for_program` duplication → `### dry` backlog row (rule of three: 2 copies);
  2 informational silent-failure notes (pre-existing broad catch's widened blast radius;
  carry `ValueError` orphan reachable only via data corruption); test-analyzer's 2–3/10
  observations. Worktrees: both agent copies auto-cleaned by the harness on completion —
  0 `agent-*` on disk at commit time; the simplifier's UNCOMMITTED edits were destroyed by
  that auto-cleanup and re-applied by hand from its report → journaled as selfheal
  observation repair 311 (mutating reviewers must commit on their agent branch).
  look-back: every applied finding was verified against the code before editing, none
  averaged into a vote; the one bug's design-intent was checked against §4.7 + D4 before
  fixing, and the fix degrades to today's default (program routing), never a new route.
- [x] Step 7: DONE — fresh evidence after ALL fixes: full `pytest tests/` → 8768 passed /
  7 skipped / 1 xfailed (37.27s); ruff + format + mypy clean on all 14 changed files;
  dry-symbols regenerated post-format (the shards embed line numbers — regen before format
  went stale, caught by the drift-lock, regenerated again).
  look-back: ONE full-suite run (of four) showed a single non-reproducing failure right after
  the second master merge, under a live selfheal conductor loading the box; two subsequent
  full runs green (the hand-off already records the same 1-in-4 producer-dialog album flake,
  unattributed). Honestly noted, not chased to attribution — pre-existing observation stands.
- [x] Step 8: DONE — post-work fixes committed: `120302d8e` (steps 1–5, brain-sync token) ·
  `549058022` (step 6). Nothing left uncommitted but step 9's docs.
  look-back: stage/commit in separate calls throughout; the brain gate's token requirement
  was satisfied by the actually-run brain-template gate, not a bare token.
- [x] Step 9: DONE — citation-sweep: 2026-08-01-primary-and-transition-design.md +
  2026-08-01-primary-and-transition-plan.md + handoff/primary-and-transition.md → cited ONLY
  by each other + the backlog row `primary-and-transition` — all four deleted together,
  0 external hits repointed (grep evidence over docs/ .claude/ ai/ apps/ libs/). Design
  deleted (single-phase design — «One phase (no split)»). Orphan sweep: 0 orphans (every
  plans/+handoff/ file matches a backlog row). Worktree-branch sweep:
  `worktree-agent-ac0122d6ca3fc0913` deleted (tip `120302d8e` = this branch's own commit,
  zero unique work; the other agent branch was already auto-removed); `selfheal-*` worktrees
  belong to the LIVE selfheal machine — untouched. Next phase: `lab-topic-dialog` (backlog
  row, NEXT: Design) is a NEW un-seeded phase — per `process.md` its hand-off is created when
  ITS Design completes; the backlog row IS the seed, nothing to create. Master merged INTO
  this branch twice (selfheal-only, zero overlap, full suite green after each); the reverse
  fast-forward of master is PREPARED but NOT executed — the main checkout holds another
  session's LIVE uncommitted selfheal work (`model.py`, migration 005, `kpi.json` — the last
  overlaps this branch), so the ff is the owner's/next free session's one-liner:
  `git -C /root/clinic-bot merge --ff-only worktree-primary-transition`, then
  `git -C /root/clinic-bot worktree remove .claude/worktrees/primary-transition &&
  git -C /root/clinic-bot worktree prune`.
  look-back: checked the main checkout's dirt twice before deciding not to touch it — the
  kpi.json overlap makes the ff refuse anyway; nothing about this branch blocks the next
  session; deletions verified by re-grep (1 remaining mention = the dry row's attribution).

## Post-close addendum — owner-ordered backlog sweep (2026-08-03)
- [x] Owner's word («они в мастер и можно снести верно») — deleted the Обзвон-1 row + its
  three files and the Конвейер-2 Врач row (dev fully in master's git log since July; deploy
  waits for the big-bang, blocker knowledge in memory; live-acceptance checklist stays in
  `others/acceptance/conveyor-2/`, pointer preserved in
  `docs/development/conveyor-5-brain-case-bank.md`).
  citation-sweep: 2026-07-07-obzvon-1-design.md + 2026-07-07-obzvon-1-plan.md +
  handoff/obzvon-1.md → cited by each other + the deleted backlog row + ONE external hit in
  `2026-07-07-obzvon-disposition-redesign-archive.md` §A, repointed to git log in the same
  commit; 0 other external hits.
  look-back: the seed archive stays (Обзвон-2/3 rows reference it); the Конвейер-2 design was
  already deleted at f9 Post-work, so only the row went; re-grepped after deletion — zero
  dangling references to the three deleted files outside git history.
