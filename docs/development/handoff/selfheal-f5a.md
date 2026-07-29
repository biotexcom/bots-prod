# Hand-off — selfheal-ф5а

**Backlog row:** `docs/development/backlog.md` → `### selfheal` → "selfheal-ф5а".
**Design:** `docs/development/plans/2026-07-28-selfheal-f5a-design.md` (READ FIRST — the full spec; it supersedes bootstrap D18/D22.4/D25/D27.2 where named).
**Plan:** `docs/development/plans/2026-07-28-selfheal-f5a-plan.md` (20 tasks, **ALL DONE**; amended twice at Execute — see LOCKED).

## Checklist
- [x] Design · commit `861d99207` · owner-approved 2026-07-28 in-chat
- [x] Plan · commit `3a91ce3f7`
- [x] Execute · **ALL 20 TASKS DONE.** Work commits: `1d162de11` T1 · `6538c0b14` T2 · `dfb20b270` T3 · `163c77797` T4 · `0434325ac` T6 · `03cfaff1a` T7 · `54f659375` T8 · `63b05d668` T9 · `43c405b80` T10 · `1809fcf62` T11 · `dc6a5664d` T12 · `80b13936e` T13 · `c5af5a56d` T14 · `25bab6362` T15 · `bf14faae7` T16 · `056da468c` T17 · `95fc2f1ec` T18 · `fb15ba8b4` T19 · `bee81b2c0` T20. Plan amendments: `fa5774fe3` + one inside `1809fcf62`. (T5 writes nothing to git BY DESIGN — gitignored under `others/f5a-resort/`; its outcome is live DB state + journal repair 198.)
- [ ] Post-work · commit ``

## The one thing the owner still owns
`state.doors` is **closed** (owner, 2026-07-28 19:18 UTC) and NOTHING in this phase opens it —
verified: `grep -rn "doors.*open" tooling/selfheal` shows only reads plus the decoy path that
CLOSES it. Reopening stays his word alone.

The hazard the mid-phase hand-off flagged is GONE: trial mode shipped at T16, so the first two
repairing runs land on `selfheal/trial-run-<id>` and master is untouched until he says ok.
Live `state` now holds all eight per-kind doors + `trial_runs_left=2`.

## WHAT this phase is
Make the selfheal machine actually repair and take the owner out of the loop: DB-enforce the
queue-entry contract (open ⇒ action+probe+artifact), replace the `owner_reviewed` graveyard with
`closed`+label+reason, give friction observations a mechanical 3-distinct-day promotion, open the
HOOKS door battery-gated, implement the D27.2 trial, and make the run report reach the owner in
CHAT. Ten numbered changes — design §3 — as the plan's 20 tasks.

## LOCKED decisions
- All prior LOCKED decisions from Design and Plan stand (the five owner changes (a)–(e), every
  §2.2 mechanism pick, and Plan's C1–C4). Do not re-litigate.
- **NEW at Execute — two plan amendments, both committed, both binding:**
  - **T5 step 5 moved into migration 003** (`fa5774fe3`). The step prescribed a
    column-to-column move (`result_summary := action` on fixed rows) for which no store method
    exists, while T5 step 6 forbids raw SQL — self-contradictory. 003 does it, idempotently
    (`WHERE status='fixed' AND action IS NOT NULL AND result_summary IS NULL`), which also makes
    a restored pre-f5a dump correct without re-running the pass. `action` is left NULL: the
    CHECK binds `open` only, and inventing a prescription for an already-fixed row would be
    fabricated evidence.
  - **Battery fixtures live in `/var/tmp`, NOT `others/`** (inside `1809fcf62`). The plan said
    "not /tmp, use others/" — but `checkout-claim-guard.sh:25-27` exempts
    `/tmp/*|*/others/*|*/.claude/worktrees/*`, so `others/` is exempt for the SAME reason, and
    7 of 9 scenarios reported a false FAIL. Generalized rule now written into the battery: a
    path-scoped gate's fixture must live where the gate actually LOOKS.

## SCOPE of next step (Post-work)
Run the strict sequential quality gate (`dev-post-work`): `/lint` → `/test-quality` → `/audit`
→ the reviewer fan-out → fix every finding → then the phase's own close-out (delete design,
plan and hand-off; seed the next phase's row). Nothing is left half-applied to clean up first.

What Post-work is walking into: 20 commits on `master`, ~40 files, zero bot code touched. The
diff is `tooling/selfheal/**`, `tests/**`, `.claude/**` (rules, hooks, skills, batteries) and
`docs/**`. `pytest tests/` is 8277 passed / 2 skipped / 1 xfailed at close; all seven batteries
green; ruff + mypy clean over the whole phase diff.

## READ-FIRST
1. `docs/system/tooling/selfheal.md` — the spec, synced to the shipped machine at T20. It is
   now the fastest way to understand what this phase built; the design says WHY, this says WHAT.
2. This file's GOTCHAS — every one was found by RUNNING something, not by reading.
3. `.claude/rules/testing.md` §1 — `pytest tests/` is the ONE canonical command for a green
   claim. The suite is ~30 s.
4. `docs/development/plans/2026-07-28-selfheal-f5a-design.md` §5 (grill G1–G10) — the failure
   modes the phase was built against; useful as a review checklist for the fan-out.

## GOTCHAS
- **`conductor.py` is 904 against the 1000-line shrink-only cap.** Three extractions kept it
  there: `works.py` (T1), `hook_repair.py` (T15), `trial.py` (T18). Any Post-work fix that adds
  to the conductor must extract, not append.
- **A battery whose fixture fails to INSERT reads as a PASSING battery.** Migration 003 refused
  battery-c's raw-SQL lease fixture, `REP_ID` came back empty, and the write-gate exits 0 on an
  empty `SELFHEAL_REPAIR_ID` — so two scenarios passed VACUOUSLY while three failed. Fixed, and
  the fixture now asserts `REP_ID` is non-empty (repair 209). If a review touches any battery,
  check its fixture actually took effect.
- **Battery fixtures must live in `/var/tmp`.** `/tmp`, `others/` AND `.claude/worktrees/` are
  all scratch exemptions of the checkout-claim guard, so a fixture in any of them makes every
  scenario report a false result.
- **Every governed repair writes `others/harden/marker.md` into its worktree**, and it stays out
  of the landing diff ONLY because `others/` is gitignored (`.gitignore:34`). Remove that ignore
  and `validate_diff_scope` refuses EVERY governed repair.
- **`tests/apps/potential/scenarios/test_producer_dialog_e2e.py` has an order-dependent flake**
  (~1 in 8), PRE-EXISTING and unrelated to selfheal (repair 199). If the suite goes red there,
  re-run before investigating.
- **A mandated self-check subagent HUNG for 25 minutes** during T20 and nothing surfaced it —
  the owner noticed before the machine did (repair 214). `self-check.md` §5 has no time budget
  and no stalled-agent branch. If Post-work dispatches probes, watch the clock yourself.
- **The stray worktree was NOT removed.** `.claude/worktrees/fix-6-postwork` is locked by pid
  3937943, a LIVE `claude --resume` (3+ days). Force-removing it would rip the directory from
  under another session. It also doubles any whole-repo `/prove-pure-move` multiset — scope that
  command to the trees under change.
- `require-selfverify.sh` greps `^## Self-verify`, so a NUMBERED heading silently fails the gate
  (now repair 183, equipped). Staging and committing in ONE Bash call is BLOCKED while a
  plan/design doc is dirty — stage in a separate call.

## NOT DONE / residual (mandatory)
- **Post-work has NOT run.** `/lint`, `/test-quality`, `/audit` and the reviewer fan-out are all
  still owed; this session ran only the per-task gates (full `pytest tests/`, ruff, mypy,
  batteries). No bug-hunting review of the diff has happened — that is Post-work's job by house
  rule (owner 2026-07-08), deliberately not done here.
- **The machine has never RUN with this code.** Everything is proven by tests, batteries and
  hand-probes; no Saturday pass has executed against it, because the breaker is closed. The
  trial exists precisely to be that first real run.
- **`conductor.py` is 904, over the plan's own <900 target** (the enforced cap is 1000 and the
  ratchet is green). I stopped extracting rather than contort the module further for a
  self-imposed number; stated, not hidden.
- **The live `selfheal` DB was modified** by T5+T6 (65 rows re-sorted, three CHECKs added) and
  by T9/T16's seeds (eight door rows + `trial_runs_left`). Rollback: `others/f5a-resort/before.sql`
  (`pg_dump` taken before any change).
- **Two design citations remain agent-reported colour**, never self-verified at source (design
  §6 lists them): k8s failureThreshold · CloudWatch M-of-N · PagerDuty ack law · motd mechanics
  · stale-bot two-stage · self-healing-CI cap-2. Non-load-bearing.
- **The stray worktree survives** (see GOTCHAS) — deliberately, its lock holder is alive.
- Journaled selfheal observations this session: **5** — repairs 198 (the re-sort pass), 199 (the
  E2E flake), 209 (the writer sweep missing bash/psql writers), 214 (the hung self-check
  subagent), 216 (the fresh reader finding contradictions this phase created).

## Self-review (mandatory)
- **MISS:** my T4 writer-conformance sweep enumerated producers by DIRECTORY (`tooling/`,
  `tests/`) and I called it complete — but the batteries write rows with raw `psql`, and
  migration 003 broke one. It surfaced eight tasks later, by luck. Habit for the next contract
  change: enumerate writers by SEARCHING for the table name across ALL languages
  (`grep -rn "INSERT INTO repairs" --include='*.py' --include='*.sh'`), never by walking the
  directories I expect writers to live in.
- **MISS:** I wrote governance prose at T18/T20 and believed it was done, then the mandatory
  fresh reader found ELEVEN issues in it — including two outright contradictions this phase
  created, one of which (the closed subagent-exception list) I had already tripped over live and
  had to stop and ask the owner about. Writing prose and reading it in the same session hides
  exactly what a zero-context reader finds in minutes. Habit: dispatch the reader BEFORE
  believing the wording is finished, not as a rubber stamp at the end.
- **MISS:** three of my own battery scenarios passed an explicit flag/mode, which made them
  blind to a reverted DEFAULT — the exact regression they exist to catch. Caught only because I
  ran a non-vacuity proof against a neutered hook. Habit: a scenario asserts the INSTALLED
  default wherever the default is the thing under test.
- **SIMPLER:** `merge_friction_hit` started in `journal.py` per the plan and immediately closed
  an import cycle with `store.py`. The leaf module `journal_meta.py` is the right shape and I
  should have seen the cycle from the plan's own interface listing before writing a line.
- **TIME leak:** ~45 minutes across two false-FAIL battery runs (fixtures in an exempt path,
  then a scenario testing the wrong thing) and one hung subagent. The first two were preventable
  by two greps; the third is now repair 214.

## NEXT
Post-work — invoke `dev-post-work`. It owns the quality chain, the reviewer fan-out, and this
phase's close-out (delete the design, the plan and this hand-off; seed the next phase's row).
No approval is pending; the owner approved the design 2026-07-28 and Execute asked for exactly
one thing — the go for the fresh-reader subagent — which he gave.

## OUT of scope
Design §7 verbatim: prod brains door · `others/` autonomous deletion · any outside delivery ·
`settings.json` + new-hook wiring · resolving the ~23 owner-class findings · the retro's LLM half
beyond the contract rewrite · ф6–ф9 · miner/packages/decoy-holdback/limits numbers · battery
mutation-testing. Plus: do NOT open the doors, do NOT touch the frozen limits, do NOT add a
`# noqa` or an allowlist entry to get past a ratchet, and do NOT commit
`scripts/claude-account/README.md` — it is another session's uncommitted work.
