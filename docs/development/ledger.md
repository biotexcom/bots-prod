# Ledger — lab-dob-cross-check · POST-WORK (2026-08-06)

Session model **Fable 5** — matches the stage table (`agent-models.md`: Post-work = Fable +
ultracode; the review fan-out is where agents may work). The phase was already MERGED to
master (`563ac9178`, owner's word 2026-08-06), so every finding was fixed on master as its
own commit. Subagents used ONLY at step 6 (the one permitted step).

## Step ledger

- [x] Step 0 (verify-gate): DONE — two consecutive full runs green (RUN A + RUN B, each
  `9252 passed, 0 failed`); the first attempt's run 1 had 2 failures in
  `test_instant_topic.py`, proven to be the JOURNALED repair-545 flake (same module-level
  `_ANCHOR_TASKS` mechanism, module imports `drain_pending_anchor_tasks`; this phase never
  touched the watchman) — new manifestation journaled as repair 555. Targeted ×3 green on
  BOTH flaked modules (board_service 14×3, instant_topic 6×3). Anti-reward-hacking test-diff
  read: the deleted «schema must be None» pins were queue §8's deliberate reversal with a
  STRONGER replacement (`test_perception_contract.py`, 15 tests); the deleted hypothesis test
  was only re-wrapped; `SILENT_VERDICTS` pins got stronger. No weakened assertion.
  look-back: I almost trusted the first red as «the known flake» on the test NAME alone —
  what earned the verdict was tracing the import to `_ANCHOR_TASKS`; names lie, imports don't.
- [x] Step 1 (/lint): DONE — ruff on the phase's 31 changed .py files: All checks passed,
  already formatted; `uv run mypy apps libs main.py`: Success, 661 files. Zero fixes needed.
  look-back: nothing missed — Execute's per-task gates left nothing for this step.
- [x] Step 2 (conditional gates): DONE — /db-audit TRIGGERED (two new reads in
  `lab_repo.py`): no findings — PK lookups + `idx_lab_sends_lab` leading-column match,
  parameterized, `->>` projection needs no GIN, zero service-layer SQL, zero migrations.
  /e2e TRIGGERED (intake flow changed): every new behaviour covered at the real-DB
  service-integration level + the dialog seam; a duplicate e2e journey would re-exercise the
  same mocked boundaries — 0 new tests, reasoned. /mock-sync NOT triggered (grep: no new
  `bot.*` calls or update types). /perf NOT triggered (no hot path — Gemini I/O dominates).
  Doc-template gates TRIGGERED: brain token direction re-verified from the OLD file (no token
  dropped; new tokens `wrong_dob`/`printed=`/`passport=`/`mixup_answer` all live in code and
  pinned by `test_lab_operator_brain_drift.py`); spec citations re-grepped (6/6 exist);
  retired-behaviour sweep 0 hits.
  look-back: the e2e no-new-tests call is the one I re-checked twice — the harness drives the
  service directly with the same mocks, so the only uncovered surface is the live room, which
  is the owner-acceptance residual, not a test gap.
- [x] Step 3 (dry gate): DONE — `tooling/dry/check.sh` GREEN. jscpd 40 pairs, 0 new →
  probe cross-check: no new radar pairs (recorded NEITHER hit nor miss). Hatches 0 (+0).
  delta read: 0 new symbols since last commit, 0 card candidates (the phase sharded at
  Execute). `### dry` do-or-drop: 3 rows, ages 3–10 days, none over a month. The uncommitted
  `kpi.json` runs 66→69 (another session's counter, stashed around the merge) committed at
  step 6's pre-dispatch commit.
  look-back: my step-6 pre-dispatch commit initially swept 7 stamp-only shard rewrites the
  gate had staged — caught by reading the commit stat, amended out per the hand-off's own
  gotcha; the habit is `git show --stat` after EVERY commit, not only before.
- [x] Step 4 (/test-quality): DONE — five manual mutation probes on the new logic: DOB
  equality flip KILLED (6 failures) · disarm no-op KILLED (1) · cleared-mark inversion
  KILLED (5) · marker printed/passport swap KILLED (3) · dropping `_parse_form_date`'s
  `[:10]` slice SURVIVED — the ISO-datetime test used a MATCHING timestamp,
  indistinguishable from a parse failure. Fixed by STRENGTHENING the suite
  (`test_a_mismatching_iso_datetime_still_refuses`, proven red under the mutant, green on
  intact code; commit `97683d567`). Property tests: the file already carries two `@given`
  invariants; a date-pair property would restate `==` — none added, reasoned.
  look-back: the survived mutant taught the lesson of the day — a test that asserts the happy
  outcome of BOTH branches of a fallback pins nothing; only a diverging input separates them.
- [x] Step 5 (/audit): DONE — complexity: all flagged functions inside the committed
  C901/size ratchets (34/34, no growth). vulture 0. bandit: 5×B608 Medium/LOW-confidence,
  all PRE-EXISTING f7/f8a constant-fragment SQL (`_TOPIC_WHERE`, values parameterized) —
  recorded, no block. tighten-types: one narrow justified `type: ignore[arg-type]`
  (dict-value narrowing). try-except: the one new catch is the documented seam contract.
  pre-mortem: named risks each pinned by a test. pip-audit: no known vulnerabilities.
  gitleaks over `96cf39db2^..HEAD`: 49 commits, no leaks.
  look-back: I checked the B608s' provenance with `git blame` before dismissing them —
  «pre-existing» must be proven, not assumed from line numbers.
- [x] Step 6 (review-pr fan-out + receiving-code-review): DONE — six reviewers dispatched on
  the sha range, all `model: sonnet`; mutators (code-simplifier, pr-test-analyzer) in
  isolated worktrees with own `PG_TEST_NS`; read-only ones in the shared tree; pre-dispatch
  commit `97683d567`. Harvest: 13 findings fixed, 1 pushed back, 3 deferred+journaled.
  Fixed on master as `0daa2ba04`: the over-clear defect (2 reviewers independently — the
  stash carried the whole arrived-sibling read; now `Escalation.sibling` structural, stash
  narrowed, spec synced, multi-sibling test) · `resolve_mixup_answer` mark-write degrade
  (narrow asyncpg catch; dropped-pack-tail scenario) · the fate-hook dispatch moved above
  `pending_of_kind` (the failure-injection test EXPOSED the promised ordering did not hold
  for the READ — sharper than the reviewer's own claim) · the poller retry now queues behind
  the shared per-send lock (new `apps/lab/services/send_locks.py`; the old home was
  un-importable from the poller — `intake_batch` imports the poller) · batch-task failure log
  carries send+files context · 2 high-confidence comment-drift fixes + 1 precision rewrite ·
  `MixupOutcome` docstring disclosure · 4 coverage tests (single-token sibling ·
  cleared-set normalization · record-less marker degrade · dispatch-before-fate-write) ·
  the simplifier's one accepted change ported. PUSHED BACK: a typed FACTS model — the
  grammar is drift-locked on both sides (brain pin + service tests); churn on a proven seam.
  DEFERRED+JOURNALED: repair 553 (resubmit pre-journaling gap — queue-semantics change),
  repair 554 (stash not send-scoped; invariant lives in `open_topic`), repair 555 (flake
  evidence). Reviewer worktrees removed at harvest; agent branch deleted after merge check.
  Zero `agent-*` copies remain.
  look-back: what the fan-out proved is the writer≠reviewer split — two reviewers found the
  same defect I had personally read past at step 2 (I read `_remember_cleared_siblings` and
  saw nothing); and the pta's «untestable» ordering claim became a REAL bug the moment I ran
  the injection instead of trusting the code comment.
- [x] Step 7 (final verify): DONE — fresh evidence after ALL fixes: `uv run pytest tests/`
  → **9261 passed, 0 failed** · `uv run mypy apps libs main.py` → Success, **662** files
  (send_locks joined) · ruff clean + formatted on every changed file · board_service
  targeted ×3 green (one full-run flake mid-verify was repair 545 rolling its 1-in-3 dice;
  re-proven per the hand-off's own rule).
  look-back: the shard lock went red TWICE because I regenerated symbols BEFORE `ruff
  format` — the shards record line numbers, so regen must be the LAST writer. Order of
  mechanical steps is part of the fix, not an afterthought.
- [x] Step 8 (/commit): DONE — `0daa2ba04` (17 files, every finding's what+why in the body,
  files by explicit pathspec). Earlier step-4 artifact rode `97683d567`.
  look-back: one commit for the harvest instead of per-finding commits — the findings
  interleave across the same four files; the body carries per-finding provenance instead.
- [x] Step 9 (close the phase): DONE — citation-sweep: 3 files checked
  (`2026-08-05-lab-dob-cross-check-design.md` · `2026-08-05-lab-dob-cross-check-plan.md` ·
  `handoff/lab-dob-cross-check.md`) → the ONLY citations lived in the backlog row deleted in
  this same commit → 0 repointed. Deleted: design + plan + hand-off + backlog row 64 (the
  design is single-phase — no other row references it). Orphan sweep: every remaining
  plans/handoff file has a live backlog row — 0 orphans. Worktree-branch sweep:
  `worktree-agent-a544df912446277da` was fully merged (pointed at `97683d567`) → deleted;
  the other five branches belong to LIVE parallel worktrees (lab-two-rooms, launchpad,
  prescription-carrier, selfheal-f6-passports, acceptance-bug-queue) — untouched. No next
  phase is seeded: no successor is named anywhere, and the next lab phase (two-rooms) is
  being designed RIGHT NOW by a parallel session — seeding here would collide. No deploy.
  look-back: the sweep's one judgment call was the five live branches — the rule scopes the
  sweep to `worktree-agent-*`, and touching a parallel session's checkout would be the exact
  collision the claim system exists to prevent.

## Selfheal observations journaled this session

**3** — repair 553 (resubmit pre-journaling gap, plan-blindspot) · repair 554 (stash not
send-scoped, plan-blindspot) · repair 555 (repair-545 flake manifests via
`test_instant_topic.py` too, gate-friction).

## NOT claimed

- The live room behaviour (does the brain's wrong-dob sentence read well; does the mix-up
  question read like a colleague's) is still owner acceptance — no mock can prove it.
- NOT deployed; no push. Both need the owner's explicit ask.
- The over-clear fix narrows `mixup_cleared_names` to the FLAGGED names. A joined file's
  flagged sibling still clears through the one answer (the design's own «one question per
  pack» ruling); only never-flagged bystanders stopped being cleared.
