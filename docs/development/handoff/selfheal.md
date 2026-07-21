# Hand-off — selfheal (ф1 Core)

**Backlog row:** `docs/development/backlog.md` → «### selfheal» (bottom section) → "selfheal-ф1 — Core".
**Design:** `docs/development/plans/2026-07-20-selfopt-bootstrap-design.md` (the full spec: §§1–8, D1–D30, build inventory §3).
**Plan:** `docs/development/plans/2026-07-21-selfheal-f1-plan.md` (the executor's contract — 15 tasks, full DDL/code/contracts; amended at T12, see GOTCHAS).

## Checklist
- [x] Design · commit `b21e4bcd`
- [x] Plan · commit `f74429ee`
- [x] Execute · commit `672250ba` (T14 install; task chain `2d6e4323`→`672250ba` + audit `b8f04c07` + guard-fix `ee64aa77`)
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
selfheal-ф1 "Core" — the first construction phase of the instruction-estate self-repair machine.
Shipped: the `selfheal` Postgres DB (6 tables) provisioned LIVE with the estate registry, the
first repair queue, and a metrics baseline mined from session records; the sanitize/redact
write choke point; the ф1 drift-lock guards; and the owner-installed hook batch (numbers line,
compaction pair, ConfigChange watchman, worktree-exemption removal, hand-off self-review gate)
plus the governed rule texts (`selfheal.md`, `agent-models.md`, CLAUDE.md order block).

## LOCKED decisions
- ONE design serves all nine phases; no further designs (D30). ф1–ф5 by hand; ф6–ф9 autonomous.
- Everything data-shaped lives in the DB; files only for instructions (D19). Doors map D18 +
  circuit breaker D27.1 + frozen limits D22. Verifier independence D29-C3. Advisor policy D26.
- Naming `selfheal` everywhere. Out of scope forever: night CODE runs, live-run auto-acceptance,
  prod-brain repairs, Telegram (D30).
- **Owner 2026-07-21: the whole ф1 ran ON THIS WORKTREE BRANCH (`worktree-selfopt-bootstrap-design`);
  merge into master ONCE at ф1 Post-work.** Expect a small conflict on `docs/development/ledger.md`
  (take THIS branch's side).
- **Owner 2026-07-21: the batch was INSTALLED («ставим»)** — T14 done, not deferred.
- **Owner 2026-07-21: batteries survive the batch-dir deletion.** At Post-work, DELETE
  `docs/development/selfheal-f1-batch/` EXCEPT `battery-compaction.sh` + `battery-b.sh`, which
  MOVE to `tooling/selfheal/batteries/` (the machine's home — a hook without a recorded battery
  is itself an estate defect per the audit §5; do not orphan the 5 new hooks). Fix the two
  batteries' internal paths + their `here=`/staged-copy references after the move so they run
  against the INSTALLED hooks. The `.diff`/`.new`/`install.sh`/`README.md`/`*.rule.md`/order-block
  are one-shot — their content now lives in `.claude/`, git log is the archive.

## SCOPE of next step (Post-work)
1. **Merge this branch into master** (owner-locked) — resolve the `ledger.md` conflict THIS side.
2. Run the quality-gate chain per `dev-post-work`: `/lint` → `/test-quality` → `/audit` (+ the
   conditional commands). Expect the 17 pre-existing test-file ruff errors + the `apps/lab`
   jscpd clone (both NOT this phase — see NOT DONE) to be flagged; they are grandfathered debt,
   not ф1 regressions — note-and-proceed, do not fix out of scope.
3. **Batteries move** (LOCKED above) — `git mv` the two battery scripts to
   `tooling/selfheal/batteries/`, repoint their paths, re-run both green, THEN delete the rest of
   `docs/development/selfheal-f1-batch/`.
4. Orphan sweep; DELETE the ф1 plan + this hand-off + the backlog row; SEED ф2 (Harden reform)
   from the design + backlog row.
5. **Every hand-off commit from here needs a non-empty `## Self-review` section** (the gate
   `dev-ledger-gate.sh` this phase installed enforces it — this file already carries one).

## READ-FIRST
1. The PLAN in full (`2026-07-21-selfheal-f1-plan.md`) — Task 15 = the close checklist; the
   amendment note in clarify #13 records the staging-dir move.
2. `docs/development/ledger.md` — the Execute step ledger §1–§7 with every commit sha + the live
   provisioning counts (the evidence Post-work confirms rather than re-derives).
3. `docs/development/selfheal-f1-batch/README.md` — the owner's click brief; names each installed
   hook/text and its battery verdict (delete after the batteries move out).
4. Design §3-F/§3-J — ф2 material (harden reform, rules-gate, per-repair write gate) for the seed.

## GOTCHAS
- **Live DB is real and provisioned.** `psql -d selfheal` exists on the native PG (socket DSN
  `postgresql:///selfheal`). 137 repair rows now (28 seeds + the 1 self-heal journal row id 29
  from the guard fix). Rollback = `dropdb selfheal` (derived, reseedable). It is NOT in
  `db/migrate.py` and repo tests never touch it (throwaway `selfheal_test_*` on :5433 only).
- **Rule guards were BLIND in worktrees — fixed (`ee64aa77`).** `tests/test_rule_guards_drift.py::_rel`
  split on the literal `/clinic-bot/`; in a worktree every path kept the `.claude/worktrees/<name>/`
  prefix so no allowlist matched → 5 of 9 guards false-fired. Proven pre-existing (identical fail
  at `52eef2c3`, before ф1's first line). Now anchored on `_REPO_ROOT`. This file was NOT in the
  plan's map — the fix was owner-authorized in-session, and journaled as repair row `f1-rel-worktree-blind`
  (status=fixed, verifier PENDING — a fixer must not grade its own repair; Post-work or a fresh
  session should run the fresh-verifier confirmation before marking outcome=holding).
- **Staging dir moved out of `plans/`** (T12 amendment): `require-selfverify.sh:27-28` treats every
  `.md` under `docs/development/plans/` as a Plan doc and blocked the batch README. It lives at
  `docs/development/selfheal-f1-batch/`. Journaled (`process-observations.md`, gate-friction row).
- **battery-b scenario 4 was fixed post-install** (`672250ba`): it read the INSTALLED
  require-harden-marker for its pre-patch baseline, but the install had already patched it →
  false FAIL. It now reconstructs the baseline by reverse-applying the staged diff. Re-run both
  batteries after the Post-work move to confirm they still pass against the installed hooks.
- **The self-review gate is now LIVE** — an installed `dev-ledger-gate.sh` blocks any hand-off
  commit lacking a non-empty `## Self-review` section. The worktree copy of the `dev-hand-off`
  SKILL.md was patched to describe it; the MAIN-checkout skill is unpatched until the merge.
- **ConfigChange watchman is armed:** any settings/hooks edit not matching
  `.claude/approved-config.sha256` exits 2. After an OWNER-approved change, regenerate:
  `bash .claude/hooks/lib-config-sha.sh > .claude/approved-config.sha256`. Scope = project +
  local settings matchers only.

## NOT DONE / residual (mandatory)
- **Post-work not started** — merge-to-master, the quality-gate chain, the batteries move, and
  the phase close/seed all belong to the next session.
- **rule-guard fix verifier pending** — `ee64aa77` is journaled as fixed but a fresh
  zero-context verifier has NOT confirmed it (the fixer must not self-grade; D29-C3). Run the
  confirmation at Post-work, then set repair id 29 `outcome`.
- **Pre-existing debt surfaced, deliberately NOT fixed (out of ф1 scope):** 17 ruff errors in
  older `apps/` test files (the retro-П3 mypy/ruff-on-tests debt); 1 jscpd clone inside
  `apps/lab/services/intake_queue_poller.py` (last touched `904d8ab1`, f8c). ф1 changed 0 files
  under `apps/`.
- **Deferred by design:** package/CLI/`kind=memory` registry rows → ф4; `docs/system` specs rows
  → ф8; the machine's own system spec → ф4 (D27.5); named-PII redaction (only phones + secrets
  at ф1, limit stated in `sanitize.py` docstring); watchman scope = project+local settings only.
- **Memory index refresh** for this phase's shipped state — still pending (a session end-of-memory
  pass; carried from the design session's residual).
- ф3 advisor probes (design D26) untouched, as designed.

## Self-review
- **What I missed at Plan that bit at Execute:** two path assumptions. (1) The batch under
  `plans/` collided with `require-selfverify.sh` (dir move + amendment). (2) `_rel`'s
  `/clinic-bot/` split made the whole rule-guard suite blind in worktrees — the plan ran the full
  suite only at T15, so a worktree-wide guard failure was invisible until the end. Lesson for ф2:
  when a phase runs on a worktree branch, a full `pytest tests/` belongs at the FIRST task, not
  only the last — a worktree-path bug in shared test infra hides until then.
- **What I did twice:** re-ran `install.sh` end-to-end after fixing battery-b instead of just the
  battery — cheap (idempotent) but a targeted battery re-run would have sufficed. Minor.
- **What could be simpler:** the batch generated both `.new` files AND `.diff` files; the diffs
  are what `install.sh` applies, the `.new` files exist only so the owner can read the whole
  patched file. Defensible for review, but it is two representations of one change — a candidate
  for ф2 to collapse if the owner never reads the `.new` variant.
- **Where time leaked:** the DRY/lint verdicts needed cross-checking against the pre-phase commit
  to prove the flagged debt was not mine — unavoidable given the shared-suite noise, but it is the
  same "is this failure mine?" tax the P3 mypy-ratchet proposal (seeded as repair `retro18-p3`)
  targets. Confirms that repair's value.

## NEXT
Post-work — invoke `dev-post-work` → merge to master, run the quality-gate chain, move the
batteries, delete ф1 docs + seed ф2, commit, `/clear`.

## OUT of scope
ф2+ material: harden reform, rules-gate, per-repair write gate, `tooling/selfheal/`
conductor/limits/leases/decoys, Saturday works, file-accumulator deaths, CLAUDE.md full rewrite,
anything autonomous. Prod brains, night code runs, Telegram — out of the whole design (D30).
Do NOT fix the pre-existing `apps/` ruff/jscpd debt — it is not this phase's.
