# Hand-off — selfheal-ф5а

**Backlog row:** `docs/development/backlog.md` → `### selfheal` → "selfheal-ф5а".
**Design:** `docs/development/plans/2026-07-28-selfheal-f5a-design.md` (READ FIRST — the full spec; it supersedes bootstrap D18/D22.4/D25/D27.2 where named).
**Plan:** `docs/development/plans/2026-07-28-selfheal-f5a-plan.md` (20 tasks; **T1–T14 are DONE**, amended twice at Execute — see LOCKED).

## Checklist
- [x] Design · commit `861d99207` · owner-approved 2026-07-28 in-chat
- [x] Plan · commit `3a91ce3f7`
- [ ] Execute · **PARTIAL — T1–T14 landed, T15–T20 remain.** Work commits: `1d162de11` T1 · `6538c0b14` T2 · `dfb20b270` T3 · `163c77797` T4 · `fa5774fe3` plan amendment · `0434325ac` T6 · `03cfaff1a` T7 · `54f659375` T8 · `63b05d668` T9 · `43c405b80` T10 · `1809fcf62` T11 · `dc6a5664d` T12 · `80b13936e` T13 · `c5af5a56d` T14. (T5 writes nothing to git BY DESIGN — its artefacts are gitignored under `others/f5a-resort/`; its outcome is live DB state + journal repair 198.)
- [ ] Post-work · commit ``

## 🔴 READ THIS FIRST — the one live hazard
**Do NOT reopen the global `doors` breaker until T16 (trial mode) lands.** Trial mode is the
D27.2 safeguard that sends the first two runs to a `selfheal/trial-run-<id>` branch instead of
master. It is NOT built. Everything else in the repair chain IS built and gated, so an open
breaker today would repair correctly but land **straight on master with no trial branch to
review**. `state.doors` is `closed` right now (owner, 2026-07-28 19:18 UTC) and nothing in this
session touched it.

Everything else is safe to leave as-is: `door_hook` is open in `state`, but T14's battery leg
means a hook repair cannot merge without its manifest battery running GREEN against MASTER's
copy — the door and its judge landed together, deliberately.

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

## SCOPE of next step (Execute, resuming at T15)
Work plan tasks **T15 → T20 IN ORDER**, each with its own commit (`f5a(T<n>): …`). The plan's
per-task sections are unchanged and still accurate for these six; nothing in T1–T14 invalidated
their file lists. Summary of what remains:
- **T15** post-merge belt: `worktrees.revert_commit` + `restamp_config_manifest`; after a landed
  `kind='hook'` repair re-run the battery against the INSTALLED hooks — red/error ⇒ revert +
  `status='reverted'` + `meta.revert_reason`; green ⇒ re-stamp `.claude/approved-config.sha256`
  in the conductor's OWN commit (plan C2, owner-confirmed).
- **T16** trial mode — **the hazard above; do this one first if you only do one.**
- **T17** Saturday battery sweep + the checker's unreported-run finding; `_Tally.sweep_findings`.
- **T18** the report: `RunResult.report_pending`, `finish_run` sets `state.report_pending_run`,
  `session-start.sh` gains the pending line AND the `unreviewed-fixed` → `unreported-fixed`
  rename, battery-b/c string updates + one new scenario, re-stamp
  `.claude/approved-config.sha256`, `selfheal.md` §Report.
- **T19** retro contract rewrite (equip/cluster/reject verbs in `works.ingest_retro`,
  `_RETRO_PROMPT` in `launchers.py`, `process-retro.md`).
- **T20** prose/spec/guards sync + the knowledge-sync gate.

## READ-FIRST
1. `docs/development/plans/2026-07-28-selfheal-f5a-plan.md` §6 tasks T15–T20 — each carries its
   files, interfaces with signatures, TDD steps, DoD and rollback. Written for a zero-context
   executor; follow it, do not re-derive.
2. This file's GOTCHAS — four of them were discovered by running things, not by reading.
3. `tooling/selfheal/engine/batteries.py` — the whole module is new this session and T15/T17
   both build on it (`run_battery`, `judge_hook_change`, `load_manifest`, `load_uncovered`).
4. `.claude/rules/testing.md` §1 — `pytest tests/` is the ONE canonical command for a green claim.

## GOTCHAS
- **`conductor.py` is at 920 lines against the 1000 cap** (shrink-only allowlist, cannot grow).
  T15/T17/T18 all add call-lines. The plan's T20 budget is <900, so an extraction is now
  REQUIRED, not optional. The clean cut, mirroring T1: move `_battery_admits` +
  `_open_battery_infra_finding` (~85 lines) into `engine/batteries.py`, importing `_RunContext`
  under `TYPE_CHECKING` exactly as `works.py` does.
- **The battery fixture trap, generalized.** `/tmp` AND `others/` AND `.claude/worktrees/` are
  all scratch exemptions for the checkout-claim guard. Any new battery fixture goes in
  `/var/tmp`. Every new battery must also assert its fixture actually took effect — battery-c's
  write-gate scenarios 10/12 were passing VACUOUSLY for exactly this reason (see below).
- **A battery whose fixture fails to insert reads as a PASSING battery.** Migration 003's
  `chk_open_launchable` refused battery-c's raw-SQL lease fixture (an `open` row with no
  action/probe), so `REP_ID` came back empty and `selfheal-write-gate.sh` exits 0 on an empty
  `SELFHEAL_REPAIR_ID`: scenarios 11/13/13d failed and 10/12 passed for the wrong reason. Fixed
  in `dc6a5664d`, and the fixture now asserts `REP_ID` is non-empty. Journaled as repair 209.
  **The lesson for T15–T20: a DB-contract change must sweep bash/psql writers too, not only
  `tooling/` and `tests/`.**
- **Every governed repair writes `others/harden/marker.md` into its worktree** (the fixer
  worktree writes it so `require-harden-marker.sh` admits the edit). It stays out of the landing
  diff ONLY because `others/` is gitignored (`.gitignore:34`). If that ignore were ever removed,
  `validate_diff_scope` would refuse EVERY governed repair. Documented at the function; the
  conductor sandbox fixture now carries the same ignore.
- **`tests/apps/potential/scenarios/test_producer_dialog_e2e.py` has an order-dependent flake**
  (~1 in 8). It went red once mid-session and passed 4/4 in isolation and 3/3 on full re-runs.
  It is PRE-EXISTING and unrelated to selfheal. Journaled as repair 199. If the suite goes red
  there, re-run before investigating.
- **The stray worktree was NOT removed.** `.claude/worktrees/fix-6-postwork` is still listed,
  and its lock names pid 3937943 — which is a LIVE `claude --resume` process (3d04h elapsed at
  21:20 UTC). Force-removing it would rip the directory out from under another live session, so
  I left it. It also pollutes any whole-repo `/prove-pure-move` (it is a second full checkout,
  so the head multiset roughly doubles) — scope that command to the trees under change.
- The `require-selfverify.sh` numbered-heading trap still stands: it greps `^## Self-verify`, so
  `## 8. Self-verify` silently fails the gate. (This is now repair 183 in the queue, equipped.)
- Staging and committing in ONE Bash call is BLOCKED while a plan/design doc is dirty — stage in
  a separate call first.

## NOT DONE / residual (mandatory)
- **T15–T20 are NOT DONE** — six of the plan's twenty tasks. Nothing about them is started;
  no partial edits exist for them anywhere in the tree.
- **Trial mode (T16) is not built**, so the breaker must stay closed — the 🔴 section above.
- **The knowledge-sync gate is NOT satisfied** and could not be: it is T20's deliverable
  (`docs/system/tooling/selfheal.md` via `harden-skill/spec-template.md`, plus the six
  hooks-door prose sites). No doc was synced this session, and deliberately none from memory.
- **`unreviewed-fixed` → `unreported-fixed` is NOT renamed** — it still stands in
  `session-start.sh`, `battery-b.sh`, `battery-c.sh` and `.claude/rules/selfheal.md`. That is
  T18's payload, not an oversight.
- **No hook file was edited this session.** `.claude/approved-config.sha256` is therefore
  untouched and still valid; T18 is the first task that changes a hook and owes the re-stamp.
- **The doors table in `.claude/rules/selfheal.md` still shows the OLD hooks row** ("CLOSED —
  owner button"), while `state.door_hook` is now `open`. The table↔state drift-lock is T20's
  deliverable, so the two disagree until T20 lands. Stated, not silent.
- The live `selfheal` DB WAS modified by T5+T6 (statuses re-sorted, three CHECKs added).
  Rollback: `others/f5a-resort/before.sql` (`pg_dump` taken before any change).
- Journaled selfheal observations this session: **3** — repairs 198 (the re-sort pass), 199 (the
  E2E flake), 209 (the writer-sweep gap).

## Self-review (mandatory)
- **MISS:** my writer-conformance sweep at T4 enumerated producers under `tooling/` and fixtures
  under `tests/`, and I called it complete — but the batteries write rows with raw `psql`, and
  migration 003 broke one. It surfaced six tasks later, by luck, while re-running batteries for
  an unrelated reason. Habit for the next contract change: enumerate writers by SEARCHING for
  the table name across ALL languages (`grep -rn "INSERT INTO repairs" --include='*.py'
  --include='*.sh'`), never by walking the directories I expect writers to live in.
- **MISS (near):** I wrote three batteries whose scenarios passed an explicit mode/flag, which
  made them blind to a reverted DEFAULT — the exact regression they exist to catch. Caught only
  because I ran a non-vacuity proof against a neutered hook. Habit: a battery scenario asserts
  the INSTALLED default wherever the default is the thing under test.
- **SIMPLER:** `merge_friction_hit` started in `journal.py` per the plan and immediately closed
  an import cycle with `store.py`. The leaf module `journal_meta.py` is the right shape and I
  should have seen the cycle from the plan's own interface listing (store importing a journal
  symbol) before writing a line.
- **TIME leak:** ~25 minutes went into the two false-FAIL battery runs (fixtures in an exempt
  path, then a scenario testing the wrong thing). Both were preventable by checking the guard's
  exemption list and the classifier's behaviour FIRST — two greps that would have cost a minute.

## NEXT
Execute (resume) — invoke `dev-execute` → work `docs/development/plans/2026-07-28-selfheal-f5a-plan.md`
tasks **T15–T20** in order. Consider doing **T16 first** if the owner wants the breaker reopened
sooner; the plan's dependency graph marks T16 `[P]`, so it is safe to pull forward. No approval
is pending; the owner approved the design 2026-07-28 and Execute asks nothing.

## OUT of scope
Design §7 verbatim: prod brains door · `others/` autonomous deletion · any outside delivery ·
`settings.json` + new-hook wiring · resolving the ~23 owner-class findings · the retro's LLM half
beyond the contract rewrite · ф6–ф9 · miner/packages/decoy-holdback/limits numbers · battery
mutation-testing. Plus: do NOT open the doors, do NOT touch the frozen limits, do NOT add a
`# noqa` or an allowlist entry to get past a ratchet, and do NOT commit
`scripts/claude-account/README.md` — it is another session's uncommitted work.
