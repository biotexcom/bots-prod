# Hand-off — selfheal-ф5а

**Backlog row:** `docs/development/backlog.md` → `### selfheal` → "selfheal-ф5а".
**Design:** `docs/development/plans/2026-07-28-selfheal-f5a-design.md` (READ FIRST — the full spec; it supersedes bootstrap D18/D22.4/D25/D27.2 where named).
**Plan:** — not written yet

## Checklist
- [x] Design · commit `861d99207` · owner-approved 2026-07-28 in-chat («ок» to the report presentation)
- [ ] Plan · commit ``
- [ ] Execute · commit ``
- [ ] Post-work · commit ``

## WHAT this phase is
Make the selfheal machine actually repair and take the owner out of the loop: DB-enforce the queue-entry contract (open ⇒ action+probe+artifact), replace the `owner_reviewed` graveyard with `closed`+mandatory label+reason, give friction observations a mechanical 3-distinct-day-hit promotion (recurrence reopens at N=1), open the HOOKS door battery-gated (manifest, master-owned judge, dual rerun, auto-revert on red), implement the D27.2 trial mode (2 runs → `selfheal/trial-run-<id>` branch), and make the run report reach the owner in CHAT via a nagging state flag + checker re-escalation. Ten numbered changes — design §3.

## LOCKED decisions
- The five owner changes (a)–(e) + every §2.2 mechanism pick: hybrid substrate (row-local laws = DB CHECKs binding raw psql writers; cross-entity laws = conductor/store + drift-locks) · `action` = queue-entry prescription, fixer summary moves to new `result_summary` · (artifact_id, repair_class) + distinct-calendar-day identity, 60d window, 3 hits promote, N=1 recurrence reopen · closed enum `became_task`/`rejected`/`obsolete` + MANDATORY free-text reason, DB-CHECKed · per-kind doors as `state` keys, global `doors` stays the master breaker · battery `manifest.json` as coverage ground truth; uncovered wired hook ⇒ mechanically door-shut · batteries run from MASTER's files with `HOOKS_DIR` at the target · dual rerun on red (worktree → master → retry once) with `battery_red` ≠ `battery_error` ≠ veto · merge-time diff-scope validation for ALL repairs (diff ⊆ declared + tests/**) · trial via `state.trial_runs_left=2`, per-run branch from CURRENT master · report = `report_pending_run` flag + session-start numbers line + `mark_report_shown()` one-call clear + checker re-escalation >7d · proposal idle 90d → obsolete; waiting unclaimed 90d → rejected (reasons templated).
- settings.json closed forever (no door, deny+watchman+sha-lock); prod brains + memory doors closed; `others/` deletion report-only; breaker reopen owner-only; new-hook WIRING stays the owner's.
- ф5а lands BEFORE the trial; ф5а's own hook edits (session-start.sh, battery `HOOKS_DIR` params) are authorized by the owner's approval of the design (fix-6 `ai/**` precedent), each with its battery green in the same commit.

## SCOPE of next step (Plan)
Zero-context TDD plan over design §3's 10 changes (§4 detail per change): migration 002 + model/store · writer-conformance sweep (checker:239, decoys:115, seed_repairs ×12, journal, retro-ingest) · one-time re-sort pass protocol (row-by-row, re-verify the input triage) · journal lanes + counter · per-kind doors in queue/conductor · battery manifest + conductor battery leg + new batteries + Saturday sweep · trial landing · report flag + session-start.sh + selfheal.md §Report · process-retro.md rewrite + `_ingest_retro` verbs · prose/spec/guards sync (6 hooks-door sites · owner_reviewed purge · bootstrap supersede pointers · spec sections · drift-locks). Task grain ~16; the design allows splitting Execute into two sessions. Plan-time duties: context7 sweep of the two deferred facts (PG18 `ADD CONSTRAINT NOT VALID`/`VALIDATE`; CLI `--disallowedTools` per-launch variability) · enumerate wired hooks FROM settings.json at plan time (no static list — E9's registry rotted exactly that way) · verbatim rule/hook text drafts where feasible (rules-gate + fresh-reader check land at Execute).

## READ-FIRST
1. The design, whole (it is the spec; §3 is the task map, §4 the mechanics, §5 the known failure modes with mitigations).
2. `docs/development/selfheal-f5a-input.md` — owner verbatims + the §3c triage (INPUT to the one-time pass; the pass re-verifies it).
3. `tooling/selfheal/engine/{conductor,repair_queue,launchers,worktrees,interlocks}.py` + `store.py` + `journal.py` + `checker.py` + `retro.py` + `model.py` — the exact seams being extended (design cites lines).
4. `tooling/selfheal/db/migrations/001_init.sql` (the CHECK being rebuilt) + `tooling/selfheal/batteries/*.sh` headers (the `HOOKS_DIR` house pattern in battery-c) + settings.json hooks block.
5. `docs/system/tooling/selfheal.md` — the spec change 10 syncs at Execute.

## GOTCHAS
- E2 correction: run-3's 12/12 skips were probe/artifact-SHAPE rejections (`journalctl` 00:13:14 lines, ids 1–15), NOT empty `action` — the input file's §2.2 causal story is imprecise; the design's E-table is the truth. `action` emptiness is the REPAIR-QUALITY gap, not the skip cause.
- 001's `repairs` status CHECK is auto-named — migration 002 must discover `conname` via `pg_constraint`, never hardcode a guessed name.
- `record_attempt_result` currently OVERWRITES `action` with the fixer summary — the `result_summary` column must land in the same change as the contract, or the first green fix destroys its own prescription.
- ALL five writer families of queued rows (checker · decoys · seed_repairs · journal · retro-ingest) need conformance in the SAME phase or Saturday dies at its own inserts (grill G2); `seed_repairs.py` re-seeds as `proposal`.
- Batteries: run from MASTER's battery files with `HOOKS_DIR=<worktree>/.claude/hooks`; fixtures NEVER under the gate's own scratch exemptions (`/tmp` — the checkout-claim battery false-failure lesson); `battery_error` (couldn't run) ≠ `battery_red` (ran, failed).
- The checkout-claim 9 scenarios exist ONLY as prose in the 2026-07-28 session record — re-author them as a battery file; nothing to copy from disk.
- `state` currently holds ONE row (`doors`) — seeding the `door_<kind>` keys + `trial_runs_left` is part of change 5/7, and the doors drift-lock parses the selfheal.md table against them.
- The 2026-08-01 interim is RESOLVED — owner «ок» 2026-07-28 → `state.doors=closed` (19:18 UTC; the state row carries reason + changed_by). Saturday runs its works legs (checker/miner/retro/packages, ~$4–5) but repairs nothing until the owner reopens after ф5а ships. The breaker-scope carve-out applies: ф5а's own cycle deliverables ship normally despite doors=closed (`selfheal.md` §Circuit breaker → SCOPE).
- This design was written in worktree `worktree-f5a-design`: the main checkout was claim-held by live parallel session `cf50f90c` (claim log 15:56; enforce mode day-one). Merge to master pending — see NOT DONE. The stage-vs-auxiliary claim-priority conflict is journaled as repair 193.
- The Argo attribution for error≠red did NOT verify at primary docs — the doc's provenance note (§6) lists what was self-verified; do not re-cite Argo for it.

## NOT DONE / residual
- Merge `worktree-f5a-design` → master: NOT yet done at this commit (the hand-off itself rides the merge); the claim went `stale` at 19:18, so this session performs the merge immediately after this commit — the merge commit in `git log master` is the evidence. Fallback if interrupted: `git -C /root/clinic-bot merge worktree-f5a-design`, then `git worktree remove .claude/worktrees/f5a-design && git -C /root/clinic-bot worktree prune`.
- §2.2 citations k8s failureThreshold · CloudWatch M-of-N · PagerDuty ack law · motd mechanics · stale-bot two-stage · self-healing-CI cap-2 are agent-reported color, not self-verified (the 5 load-bearing ones were — design §6 provenance).
- Journaled selfheal observations this session: 1 (repair 193 — checkout-claim stage-priority conflict).

## Self-review
- MISS: I let 3 research-agent citations into the draft before opening their sources; the ledger step caught it — 5 then verified at source, 1 (Argo) softened. Repair candidate: dev-design already mandates verify-before-write; the habit slipped under time pressure — next Design verifies citations AT WRITE time, not at the ledger.
- MISS (nearly): the input file's §2.2 causal story almost had me designing change (a) against the wrong column semantics; `journalctl` primary evidence corrected it. Habit: primary evidence before mechanism design, even when the input says "verified".
- TIME leak: the blocked Write → claim inspection → EnterWorktree detour cost ~10 minutes mid-stage; unavoidable under enforce-day-one, journaled as repair 193 so the rule/mechanism mismatch gets a real fix.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-28-selfheal-f5a-plan.md`. (Approval received 2026-07-28 — ungated. Plan-session note: `state.doors=closed` until ф5а ships; the breaker-scope carve-out lets the cycle ship its own deliverables.)

## OUT of scope
Design §7 verbatim: prod brains door · `others/` autonomous deletion · any outside delivery · settings.json + new-hook wiring · resolving the ~23 owner-class findings · the retro's LLM half beyond the contract rewrite · ф6–ф9 · miner/packages/decoy-holdback/limits numbers · battery mutation-testing (future lane).
