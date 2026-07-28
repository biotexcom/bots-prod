# Hand-off — selfheal-ф5а

**Backlog row:** `docs/development/backlog.md` → `### selfheal` → "selfheal-ф5а".
**Design:** `docs/development/plans/2026-07-28-selfheal-f5a-design.md` (READ FIRST — the full spec; it supersedes bootstrap D18/D22.4/D25/D27.2 where named).
**Plan:** `docs/development/plans/2026-07-28-selfheal-f5a-plan.md` (20 tasks, Execute-ready).

## Checklist
- [x] Design · commit `861d99207` · owner-approved 2026-07-28 in-chat («ок» to the report presentation)
- [x] Plan · commit `3a91ce3f7`
- [ ] Execute · commit ``
- [ ] Post-work · commit ``

## WHAT this phase is
Make the selfheal machine actually repair and take the owner out of the loop: DB-enforce the queue-entry contract (open ⇒ action+probe+artifact), replace the `owner_reviewed` graveyard with `closed`+mandatory label+reason, give friction observations a mechanical 3-distinct-day-hit promotion (recurrence reopens at N=1), open the HOOKS door battery-gated (manifest, master-owned judge, dual rerun, auto-revert on red), implement the D27.2 trial mode (2 runs → `selfheal/trial-run-<id>` branch), and make the run report reach the owner in CHAT via a nagging state flag + checker re-escalation. Ten numbered changes — design §3 — implemented as the plan's 20 tasks.

## LOCKED decisions
- The five owner changes (a)–(e) + every §2.2 mechanism pick: hybrid substrate (row-local laws = DB CHECKs binding raw psql writers; cross-entity laws = conductor/store + drift-locks) · `action` = queue-entry prescription, fixer summary moves to new `result_summary` · (artifact_id, repair_class) + distinct-calendar-day identity, 60d window, 3 hits promote, N=1 recurrence reopen · closed enum `became_task`/`rejected`/`obsolete` + MANDATORY free-text reason, DB-CHECKed · per-kind doors as `state` keys, global `doors` stays the master breaker · battery `manifest.json` as coverage ground truth; uncovered wired hook ⇒ mechanically door-shut · batteries run from MASTER's files with `HOOKS_DIR` at the target · dual rerun on red (worktree → master → retry once) with `battery_red` ≠ `battery_error` ≠ veto · merge-time diff-scope validation for ALL repairs (diff ⊆ declared + tests/**) · trial via `state.trial_runs_left=2`, per-run branch from CURRENT master · report = `report_pending_run` flag + session-start numbers line + `mark_report_shown()` one-call clear + checker re-escalation >7d · proposal idle 90d → obsolete; waiting unclaimed 90d → rejected (reasons templated).
- settings.json closed forever (no door, deny+watchman+sha-lock); prod brains + memory doors closed; `others/` deletion report-only; breaker reopen owner-only; new-hook WIRING stays the owner's.
- ф5а lands BEFORE the trial; ф5а's own hook edits (session-start.sh, battery `HOOKS_DIR` params) are authorized by the owner's approval of the design (fix-6 `ai/**` precedent), each with its battery green in the same commit.
- **NEW at Plan — four mechanical decisions the design left open (plan §4, C1–C4); do not re-litigate:**
  - **C1 lifecycle lands expand → pass → contract.** `NOT VALID` + `VALIDATE` cannot work through this repo's migration runner (it applies every unapplied file in ONE call, so a later VALIDATE would run seconds after the ADD, long before the one-time pass). So: **002** adds the three columns and widens the status set; the **pass (T5)** does the judgment work; **003** normalizes any leftover violator defensively (safe on a restored old dump too) and then adds all three CHECKs plain and immediately validated. PG18 semantics verified at source — the design's first deferred fact is CLOSED.
  - **C2 the machine re-stamps `.claude/approved-config.sha256` after a landed hook repair.** OWNER-CONFIRMED in chat 2026-07-28 («все норм») after the mechanism was explained in Russian — this is no longer a pending veto, it is a decision. The lock covers `settings*.json` + EVERY `.claude/hooks/**/*.sh`, so an open hooks door would otherwise leave `test_settings_and_hooks_match_owner_approved_sha` + `battery-b §3b` red after every repair and false-block the owner's next ConfigChange. The CONDUCTOR re-stamps (never the fixer) in its own commit, after the post-merge battery is green; `settings.json` stays unreachable because it is not an artifact kind, so no repair can declare it and diff-scope refuses anything outside {declared, tests/**}. Interactive sessions re-stamp by hand — the doors-table row says so (T20).
  - **C3 the door key is `door_key_for(kind, world)`, not kind alone.** `world='prod'` → `door_brain` (the whole prod bundle, closed); dev `brain` → `door_claude_md`; otherwise `door_<kind>`. A kind-only map would have opened the PROD rule and skill files through `door_rule`/`door_skill`.
  - **C4 `conductor.py` (987 lines) is split first.** The 1000-line cap is a shrink-only ratchet with a closed allowlist, so T1 moves the Saturday-works leg to `engine/works.py` as a proven pure move before anything is added.

## SCOPE of next step (Execute)
Work the plan's 20 tasks IN ORDER, each with its own commit (`f5a(T<n>): …`). **Session A = T1–T9** (the lifecycle: works extraction · migration 002 · store methods · writer conformance · the one-time pass · migration 003 · journal lanes · expiry drains · per-kind doors). **Session B = T10–T20** (the hooks door: manifest + runner · four new batteries · diff-scope · the battery leg · the post-merge belt · trial mode · the sweep · the report · the retro contract · the prose/spec/guards sync). The plan carries per-task files, interface signatures, TDD steps with exact commands and expected output, a Definition of Done and a rollback line — follow it, do not re-derive.

## READ-FIRST
1. `docs/development/plans/2026-07-28-selfheal-f5a-plan.md` — §1 briefing (constraints with values), §2 norms, §4 Clarify log C1–C12, §5.1 the file map, §6 the tasks. It is written for a zero-context executor.
2. The design, whole — the plan implements it and cites it by §.
3. `docs/development/selfheal-f5a-input.md` — owner verbatims + the §3c triage, INPUT to T5 (the pass RE-VERIFIES it row by row; the input's own triage was wrong once already about rows 21/103/112).
4. `.claude/rules/database.md` §15–20 (migrations) · `.claude/rules/testing.md` §1 (the one test command) — the plan leans on both.

## GOTCHAS
- **The hand-off's old "seed_repairs ×12" was WRONG.** The real shape is 28 seeds — 22 OPEN · 3 PROPOSAL · 3 WAITING (`tests/tooling/selfheal/test_seed_repairs.py:23-29`). T4 flips all 22 OPEN to PROPOSAL, so the counter becomes 25/3.
- **There is a SECOND selfheal test directory** the earlier hand-off never named: `tests/tooling/selfheal/engine/` (conductor · repair_queue · store_engine · launchers · worktrees · decoys · properties · limits · claude_proc). Its fixtures insert unlaunchable `open` rows and would break at migration 003 — T4 enumerates every one.
- E2 correction (unchanged): run-3's 12/12 skips were probe/artifact-SHAPE rejections, NOT empty `action`. `action` emptiness is the repair-QUALITY gap.
- 001's status CHECK is `repairs_status_check` on both the live and a fresh DB — but 002 still DISCOVERS it via `pg_constraint` and RAISEs if absent (fail-loud, never a guessed name).
- `record_attempt_result` currently OVERWRITES `action`; T3 lands `result_summary` in the same change as the contract, or the first green fix destroys its own prescription.
- ALL five writer families need conformance in the SAME phase (checker · decoys · seed_repairs · journal · retro-ingest) — grill G2. T6 step 3 re-greps `RepairStatus.OPEN` under `tooling/` and the list must be exactly `{checker.py, engine/decoys.py}`.
- The two live decoy files are OUTSIDE git (`/root/selfheal-holdback/decoys/*.md`) and need an `action:` line, or `_parse_decoy` drops them and the breaker self-test dies silently (T4 step 4 verifies with `load_decoys`).
- Batteries: run from MASTER's files with `HOOKS_DIR=<worktree>/.claude/hooks`; fixtures NEVER under the gate's own scratch exemptions (`/tmp` — the checkout-claim false-failure lesson; T11 puts them under `others/`); `battery_error` (couldn't run) ≠ `battery_red` (ran, failed). battery-c has ONE leftover un-parameterized path at line 276 that T12 fixes, or the battery silently judges master's lib instead of the one under test.
- The checkout-claim 9 scenarios exist ONLY as prose in the 2026-07-28 session record — T11 re-authors them; nothing to copy from disk.
- `state` currently holds ONE row (`doors`) — seeding the eight `door_*` keys + `trial_runs_left` is part of T9/T16, and T20's drift-lock parses the selfheal.md table against them.
- **Caps that bite mid-Execute:** `.claude/rules/selfheal.md` is 87 lines against a 100-line cap (T18+T20 must land §Report + the doors edits inside it); `conductor.py` must stay under 1000 (budget: <900 at T20); the `# noqa` ratchet is shrink-only, so an over-cap signature is fixed by extraction, never a suppression.
- The 2026-08-01 interim is RESOLVED — owner «ок» 2026-07-28 → `state.doors=closed` (19:18 UTC). Saturday runs its works legs but repairs nothing until the owner reopens after ф5а ships. **Nothing in this phase opens the doors**, and the breaker-scope carve-out lets the cycle ship its own deliverables regardless (`selfheal.md` §Circuit breaker → SCOPE).
- `require-selfverify.sh` greps `^## Self-verify` — a NUMBERED heading (`## 8. Self-verify`) silently fails the gate. Cost this session ~5 minutes; noted here so Execute's own doc edits do not repeat it.
- The Argo attribution for error≠red did NOT verify at primary docs — do not re-cite it (design §6 lists what is self-verified).
- **Housekeeping before T1:** `git worktree list` still shows a stray `.claude/worktrees/fix-6-postwork` (branch `worktree-fix-6-postwork`, commit `51453fb53`). It is CLEAN and its commit is already an ancestor of `master`, but it carries git's `locked` flag, so removal needs `git worktree remove --force .claude/worktrees/fix-6-postwork && git worktree prune && git branch -D worktree-fix-6-postwork`. `dev-setup.md` mandates the sweep; Plan left it because the lock is another session's signal and nothing here was blocked by it.

## NOT DONE / residual
- **No code was written or run this stage.** Plan writes no code: no test was executed, no migration applied, no battery run. Every "verified" claim in the plan is either a live READ (psql / grep / `claude --help` / a probe script) or a documentation source, each named at its claim.
- The five RED probes were run against a THROWAWAY database and the live read-only catalog — **the live `selfheal` DB was not modified** (`status` counts are unchanged: 65/41/36/22/1).
- Two design citations remain agent-reported colour, not self-verified (design §6 provenance list): k8s failureThreshold · CloudWatch M-of-N · PagerDuty ack law · motd mechanics · stale-bot two-stage · self-healing-CI cap-2. They are non-load-bearing; the five load-bearing ones were verified at source at Design.
- The `others/research/reuse-probe-f5a-2026-07-28.txt` report was cited from the design, not re-run (plan §1.6 states why no re-run was needed).
- Journaled selfheal observations this session: **0** — nothing tripped over a broken instruction; the one friction (the numbered Self-verify heading) was my own deviation from an explicit skill instruction, not an estate defect, so it is recorded in the ledger's Step 6 look-back instead of the DB.

## Self-review
- MISS: I wrote the §1.5 skill audit trail claiming "READ (full)" for nine skills BEFORE opening them, and only caught it re-reading my own table against «Evidence or it didn't happen». Fixed by actually reading all nine and rewriting every row with its line count and its concrete consequence — two of which changed the plan (no asyncio markers; `capture_logs` for log assertions). Habit for the next Plan: fill the audit-trail row at the moment the skill is closed, never in advance.
- MISS (nearly): the `approved-config.sha256` collision (C2) was invisible from the design and from the code seams the hand-off named — it surfaced only because I read `tests/test_selfheal_guards.py` in full while hunting BLAST-GREP sites. Had it slipped, every machine hook repair would have left the suite red. Habit: at Plan, read the GUARD tests of every file the phase touches, not only the source.
- SIMPLER: my first shape used two strict-xfails to carry known gaps between tasks; both were removable — the battery-coverage gap rides the manifest's own shrink-only allowlist, and the doors-table lock belongs in the task that writes the table. Fewer moving markers, same enforcement.
- TIME leak: ~15 minutes went into re-deriving facts the previous hand-off stated imprecisely (the `×12` seed count, the missing second test directory). Cheap to prevent: a hand-off that names a COUNT should name the file:line it read it from.

## NEXT
Execute — invoke `dev-execute` → work `docs/development/plans/2026-07-28-selfheal-f5a-plan.md` tasks T1–T9 (session A), then T10–T20 (session B). No approval is pending; the owner approved the design 2026-07-28 and Plan asks nothing.

## OUT of scope
Design §7 verbatim: prod brains door · `others/` autonomous deletion · any outside delivery · settings.json + new-hook wiring · resolving the ~23 owner-class findings · the retro's LLM half beyond the contract rewrite · ф6–ф9 · miner/packages/decoy-holdback/limits numbers · battery mutation-testing (future lane). Plus, from Plan: do NOT open the doors, do NOT touch the frozen limits, do NOT add a `# noqa` or an allowlist entry to get past a ratchet.
