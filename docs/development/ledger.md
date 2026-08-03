# Ledger — lab-one · POST-WORK (2026-08-03)

Session model Fable 5 — matches `agent-models.md` («Post-work (writer ≠ reviewer) →
Fable + ultracode»); stated at session start. Ultracode was not toggled for the
session; the review fan-out ran through the stage's sanctioned
`/pr-review-toolkit:review-pr` dispatch instead — same reviewers, same isolation
rules. Phase range reviewed: `7b7d06073..0585ad5ef` (46 commits), then the
post-work's own fixes on top (`0585ad5ef..HEAD`).

## Step ledger

- [x] Step 0: DONE — `uv run pytest tests/` → 8935 passed, 7 skipped, 1 xfailed, 0
  failed (45 s). Anti-reward-hacking: every removed assert cluster mapped to
  behaviour the phase deliberately deleted (MCP tools at T16, positive replies at
  T18, old intake operator arm); blood-wall + AFC seatbelt coverage verified as
  MIGRATED to the `record()` seam, the templates totality lock verified NARROWED
  WITH a stronger `SILENT_VERDICTS` pin. look-back: I checked deletions per
  cluster, not per line — the per-cluster mapping was 1:1 to deleted features, so
  nothing was left unjudged; one nit (the old `lab_blood_type_rejected` log
  assertion did not migrate) was verified still emitted at
  `lab_intake_service.py:1867`.
- [x] Step 1: DONE — ruff clean on all 111 changed .py files after five E501 wraps
  in `tests/test_hook_wiring_drift.py` (fixed, 6/6 green); mypy `Success: no
  issues found in 661 source files`. look-back: four of the five long lines
  predate the phase — fixed anyway since the phase opened the file; nothing else
  in the changed set was left red.
- [x] Step 2: DONE — all five triggers ran: /db-audit (migration 026 order
  load-bearing + collision-safe, no findings) · /mock-sync (zero new bot.*
  methods; parity drift-lock + 217 mock tests green) · /e2e (48 green; every
  changed flow has journeys) · /perf (ruff PERF clean; matcher sub-ms vs
  network-bound reads — no findings) · doc-template re-verify (70 spec citations
  re-grepped → found + FIXED two stale sections: the dead General-events table in
  `logging-events.md`, the deleted `_run_collected` relay narration in
  `intake.md`; 57 doc/brain drift-locks + 18 manager-skill locks green).
  look-back: the citation checker's first pass had 20 false positives from
  relative-path citations — re-ran with basename resolution before judging;
  the two REAL hits both survived the recheck.
- [x] Step 3: DONE — `tooling/dry/check.sh` GREEN (canary hit · rule-tests pass ·
  jscpd 40 pairs, 0 new, 0 healed · registry + symbols regen staged · all
  ratchets OK). delta read: 0 new symbols, 0 card candidates. Probe cross-check
  recorded: HIT (`kpi record hit` → runs 65 · hits 20 · misses 2). hatches: 0
  (+0) → no owner-proposal line. Do-or-drop: no `### dry` row older than 1 month
  (oldest 2026-07-27). look-back: the gate ran twice (before and after the fix
  batch) and stayed green both times; the second run's shard regen is its own
  commit.
- [x] Step 4: DONE — 5 live mutations, ALL KILLED (matcher threshold 2→1 · AFC
  disarm · substring arm drop · C12 ceiling-consults-activity · exchange-belt
  inversion; 1–3 failures each, reverted cleanly). One NEW hypothesis property
  pins `_edit_distance_within` against a full Wagner-Fischer reference
  (test_slot_matcher.py, 45/45 green). look-back: I mutated the two files whose
  invariants the phase created; the step-6 pr-test-analyzer then probed 11 MORE
  spots I did not, which is exactly why the fan-out exists — 4 of its mutations
  survived and are now pinned.
- [x] Step 5: DONE — gitleaks on all 45 phase commits: no leaks (BLOCKING gate
  passed). pip-audit: no known CVEs. bandit: 8×B608 all the sanctioned
  `$1/$2`-bound constant-fragment sites. vulture: 2 SDK-signature false
  positives. radon: both D-ranks byte-identical pre-existing (proven against the
  base commit); new code tops at C-rank — handed to the step-6 simplifier.
  look-back: I proved the D-ranks pre-existing by running radon on the BASE
  version rather than assuming; no high-confidence reachable issue remained.
- [x] Step 6: DONE — six reviewers dispatched on the explicit range, all sonnet;
  mutators (code-simplifier, pr-test-analyzer) in isolated worktrees with
  PG_TEST_NS, readers in the shared tree; findings triaged one at a time per
  `receiving-code-review`. Yield: TWO functional bugs introduced by the phase and
  fixed (`perception_schema_for` built at T13 but never wired — doc_type was
  enum-constrained only in a unit test; T23's identity hooks pasted into the
  Treatment manager against the plan lock) + 6 silent-failure contracts + 4
  mutation-surviving gaps pinned (harvested `230ce4b68` → `d3a59ffd0`) + 4
  simplifications (harvested `04e47704e` → `99e6e51dc`) + stale-comment sweep +
  2 new convention locks (`_ESCALATION_CATEGORY` exhaustive; `ProducerMsg`
  prefixes). Push-backs recorded with reasoning: `status_line`'s KeyError shape
  (single-seam silence is owner-locked, drift-locked already), `MatchVerdict`
  discriminant (mypy narrows it), ParamFlag/LabTransportMode dedup (below rule
  of three), prefetch surface width (extension point). Reviewer worktrees
  removed before any commit (`block-commit-on-reviewer-worktrees` enforced it);
  zero `agent-*` copies remain. look-back: the sweep-sink finding claimed the
  catch was «logged once» — verification showed `logger.exception` every time,
  so the fix narrowed the except for the BUG case only; I did not adopt the
  finding's framing, only its true half.
- [x] Step 7: DONE — fresh `uv run pytest tests/` → **8946 passed, 7 skipped,
  1 xfailed, 0 failed** (29.6 s); ruff clean on the full changed set; mypy 661
  files clean; dry gate GREEN again after the fixes. look-back: the count grew
  8935→8946 by exactly the tests the post-work added or harvested — the
  property test, the schema locks, the convention locks, the ctor-validation
  lock and the four analyzer pins; nothing else moved.
- [x] Step 8: DONE — post-work fixes committed in six commits: `0585ad5ef`
  (steps 1–5), `fe9a3c383` (review triage), `99e6e51dc` (simplifier harvest),
  `d3a59ffd0` (analyzer harvest), `013eb0fe3` (claim-guard belts), `7016e2cab`
  (shard regen). look-back: staged and committed in separate calls throughout
  (the inherited hook gotcha); nothing uncommitted remains except this step-9
  docs close.
- [x] Step 9: DONE — citation-sweep: `2026-08-03-lab-one-plan.md` +
  `2026-08-03-lab-one-design.md` + `2026-08-01-identity-findings-seed.md` +
  `handoff/lab-one.md` → hits only in `backlog.md` (the lab-one row, deleted
  with them; the `lab-dob-cross-check` row's design pointer REPOINTED to
  `docs/system/apps/lab/intake.md` §2 + `slot_matcher.py` + git log) and in
  `ledger.md` (this file, rewritten this stage). The two brain proposals in
  `docs/development/proposals/` are cited by the durable
  `conveyor-5-brain-case-bank.md` → NOT orphans, kept. Orphan sweep: every file
  in `plans/` + `handoff/` has a backlog row (mechanical check, zero hits). New
  log events registered in `logging-events.md` (`general_hint_post_failed`,
  `claim_guard_candidates_unparsed`, `lab_size_preflight_bypassed`).
  Worktree-branch sweep: `worktree-agent-accdfdf0632e49b94` +
  `worktree-agent-a5e57b0c6654ba072` deleted — their commits were harvested as
  byte-identical cherry-picks (`04e47704e`→`99e6e51dc`,
  `230ce4b68`→`d3a59ffd0`), so no unmerged work died; `prescription-carrier` +
  `selfheal-launchpad` worktrees belong to other sessions — reported, not
  touched. No next-phase seed: `lab-dob-cross-check` starts at Design un-seeded
  (hand-offs are born when Design completes). Merge to master: gated on the
  main checkout's live claim — see the close report for the executed state.
  look-back: I checked the proposals directory even though the sweep rule names
  only `plans/` + `handoff/` — it held the one citation trap (the bank), which
  is exactly what the sweep exists to catch.
