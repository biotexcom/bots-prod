# Hand-off — selfheal-engine-hardening

**Backlog row:** `docs/development/backlog.md` → §selfheal → "selfheal-engine-hardening".
**Design:** `docs/development/plans/2026-08-11-selfheal-engine-hardening-design.md` (READ FIRST — the full spec).
**Plan:** — not written yet

## Checklist
- [x] Design · commit `ee25a8030`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
PRE-PHASE 1 before selfheal-ф7 (owner word 2026-08-11): a 10-item sanitary package for the
selfheal conductor, hardening it against the environment deaths that killed runs 71/73/74 —
preflight probe, cheap-gates-first + defer-to-night, honest attempt accounting, heartbeat +
startup janitor, catch-up owner report, ready-queue scheduler, two doctrine riders, breaker
leg B mechanized, the checker phantom-citation regex fix (repair 550's true root cause), and
rejection-reason feedback into attempt 2. Design §3 has the 12-change table; §4.1–§4.12 the
detail.

## LOCKED decisions
- Attempt 2 receives the verifier's rejection REASON only, NEVER the failed diff — owner-
  committed in the seed (`a7fdaaae8`); all four literature citations re-verified at
  arxiv.org during Design 2026-08-11 (2607.26117: 33–68 % same-bug reproduction when shown
  own failed code; 2605.08563; 2303.11366; 2303.17651).
- Env death := `ok=False AND tokens==0 AND error != "timeout"`; consumes NO attempt; per-row
  cap 4 → parks `waiting` with `meta.env_death_cap`; 2 CONSECUTIVE env deaths abort the run
  with `limit_hit='env'` (design §2 fork 3, §4.3).
- Deferral = transient `systemd-run` timer to next 03:00 Europe/Kyiv, ONE retry per 48 h
  (state key `retry_scheduled_at`), TIMER-TRIGGERED runs only; MANUAL runs never defer —
  print + exit (protects the owner's drain-session pattern of 2026-08-06/11) (§4.2).
- Scheduler = in-process ready-queue (workers pull next non-conflicting row), conflict set =
  declared path ∪ grant roots; `batch_by_nonoverlap` DELETED; `merge_lock` +
  budget check + D22 order preserved (§4.6).
- Breaker leg B: ≥3 quality failures in trailing 7 d close the doors; carve-outs =
  `FRESHNESS_ROT_CLASSES` {skill_content_stale, rot_ttl_expired} (owner's fact-rot ruling
  2026-08-11) + `RECURRENCE_UNRELIABLE_CLASSES` {rot_symbol_drift}; REVERTS always count;
  evaluated at close-out beside `evaluate_decoys` (§4.8).
- Item 9's diagnosis is the CHECKER REGEX, not the rule file: `_CITATION` (checker.py:45)
  extracts phantom `.claude/approved-config.sh` out of the CORRECT `.sha256` citation —
  proven live at Design (regex run on the live rule line). Fix = extension boundary
  `(?![\w])` + regression test + close row 550 (`obsolete`) + repair its corrupted meta
  (it is a jsonb ARRAY after a bad manual `||`) + phantom sweep over open drift rows (§4.9).
- Frozen limits (D22) untouched everywhere; every new constant is an engineering default.
- OOM pre-guard NOT in scope (offered, owner did not take it) — journaled as repair 803.

## SCOPE of next step
Plan stage: turn design §4.1–§4.12 into a zero-context TDD task list. Files the plan will
task (from §3): new `tooling/selfheal/engine/preflight.py` + `engine/janitor.py` + migration
`db/migrations/007_engine_hardening.sql`; edits to `engine/conductor.py`,
`engine/launchers.py`, `engine/claude_proc.py`, `engine/repair_queue.py`,
`engine/home_estate.py`, `store.py`, `retro.py`, `checker.py`; rule edits (door contract) to
`.claude/rules/selfheal.md` (§report, §breaker, doctrine riders) + `.claude/rules/timezone.md`
(retry-schedule clause); spec sync `docs/system/tooling/selfheal.md`; data-op tasks (row 550
close + meta repair + phantom sweep; the 32 zombie rows are reaped by the janitor itself, not
by hand).

## READ-FIRST
1. The design doc §4 in full — every mechanism, signature and guard test is specified there.
2. `tooling/selfheal/engine/conductor.py` — `_run_workload` / `_run_with_pool` /
   `_process_repair` / `_attempt_repair` / `_verify_and_land`: the reorder (§4.2), tri-state
   attempt outcome (§4.3) and scheduler replacement (§4.6) all land here.
3. `tooling/selfheal/store.py` — `mark_report_shown`, `equip_repair`, `insert_run`,
   `finish_run`, the Literal closed sets (§4.5, §4.11).
4. `tests/tooling/selfheal/` layout + `tests/test_selfheal_guards.py` — where the new guard
   tests live; the limits drift-lock must stay green untouched.
5. `.claude/rules/dependency-injection.md` is NOT relevant here (no Dishka in tooling) — the
   engine's own conventions are in the module docstrings (fail-closed, C2 write choke point,
   store-only writes).

## GOTCHAS
- `require-selfverify.sh` blocks combined `git add && git commit` for plans/designs — stage
  and commit in SEPARATE Bash calls (hit live this session).
- Migration discipline: 007 must REBUILD the two CHECKs (drop + add), never edit 001; the
  conductor self-applies migrations at start (`run_selfheal_migrations`), so the schema ships
  with the code commit.
- `mark_report_shown`'s guard `test_store.py::test_mark_report_shown_stamps_and_clears_
  atomically` is CITED by `.claude/rules/selfheal.md` — extend the test, keep the name (or
  update the rule citation in the same door-contract commit).
- `works.py` imports conductor types under `TYPE_CHECKING` only — keep the one-way arrow
  when adding scheduler/tally fields.
- The claim gate runs TWICE by design (front fail-fast + pre-loop correctness); do not
  «simplify» to one call — the works legs take ~30–60 min and the owner can claim mid-run.
- Trial branches (`selfheal/trial-run-*`) are deliverables: the janitor removes trial
  WORKTREES but never those branches (`remove_trial_worktree` precedent).
- Decoys are exempt from the vacuous-probe pre-run in `_attempt_repair` — keep them exempt
  from any new pre-launch check too (their verifier exam must always run).
- Verifier env death is checked BEFORE `parse_verdict` treats an empty answer as an honest
  red (`_ask_verifier` returns the raw outcome — the check belongs in `_verify_and_land`).
- The 1500-char rejection-reason cap + «approach fresh» line are part of the LOCKED
  anti-anchoring decision, not styling.
- Free migration number: check `ls tooling/selfheal/db/migrations/` at Plan (007 assumed
  free at Design — verify, never trust the number).
- Leg-B first-deploy precondition was verified 2026-08-11 (0 reverts + 1 countable
  recurrence in trailing 7 d → count 1, no trip) — RE-RUN that query at Execute before
  wiring the trip (claim ages; the check is
  `SELECT count(*) FROM repairs WHERE status='reverted' AND updated_at > now()-interval '7 days'`
  plus the recurred query with both carve-outs, design §4.8).
- Row 550's `meta` is a jsonb ARRAY (bad manual `||` of a double-encoded string) — any
  tooling that assumes object-shaped meta will choke on it until §4.9's repair runs.

## NOT DONE / residual (mandatory)
- No code written, no tests written — Design produced the doc + this hand-off only.
- Spec deltas (`docs/system/tooling/selfheal.md`) are ENUMERATED in §4.12 but not drafted as
  text — finalize at Execute per the knowledge-sync gate.
- `systemd-run` availability assumed from the running systemd timer, not probed with a live
  `systemd-run --on-calendar` dry run — Plan/Execute should smoke it once
  (`systemd-run --on-active=1min --unit=selfheal-probe true` + `systemctl status`).
- The exact regex form `(?![\w])` was validated by reasoning + a positive/negative pair in
  the design, not yet against the full corpus of existing citations — Execute's regression
  test must run `cited_paths` over every registered artifact text and diff the extraction
  set before/after (only phantoms may disappear).
- Claim «run 72 skipped at minute 17» (seed) — timing not re-derived from logs (the $6.73 +
  planned=0 facts were verified); harmless colour, not load-bearing.

## Self-review (mandatory)
- MISSED initially, caught on the pass: retro-closed rows carry `run_id NULL` — the catch-up
  stamp set had to key on `run_id IS NOT NULL` or the report query would show eternal noise;
  now stated in §4.5.
- TIME leak: read `works.py` in full when only the leg order + ingest seam mattered — the
  attempt-loop files deserved the depth, works.py could have been a targeted read.
- SIMPLER: the deferral retry cap went through two mechanisms (systemd unit-name collision →
  rejected as unqueryable) before landing on the `retry_scheduled_at` state key — the state
  table was the obvious home from the start (it already holds `trial_runs_left`).

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-08-11-selfheal-engine-hardening-plan.md`.

## OUT of scope
The OOM cause itself (repair 803 holds the pre-guard idea) · hook-shadow (pre-phase 2, its
own design) · full drift recurrence/seed-key semantics repair (repair 802) · any frozen-limit
change · `settings.json` and hook WIRING (forever owner's) · bot code (`apps/`, `libs/`
beyond READING `classify_error`/timezone — the phase never edits `libs/**`).

Observations journaled this session: 2 (repairs 802, 803).
