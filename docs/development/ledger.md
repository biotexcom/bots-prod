# Ledger — selfheal-engine-hardening PLAN (2026-08-11)

Plan doc: `docs/development/plans/2026-08-11-selfheal-engine-hardening-plan.md`.
Design: `docs/development/plans/2026-08-11-selfheal-engine-hardening-design.md` (commit `ee25a8030`).
Session: interactive, main context only — ZERO subagents (dev-plan forbids them at Plan; the
one sanctioned dispatch of this phase, the rule-wording reader, is TASKED to Execute at T14).

## Step ledger

- [x] Step 1 (Read everything): DONE — read IN FULL: the design doc; `.claude/rules/process.md`
  + `selfheal.md` + `timezone.md` + `database.md`/`testing.md`/`logging.md`/`error-handling.md`
  (auto-loaded); the code this phase changes — `conductor.py` (1086 l), `home_estate.py`
  (1235 l), `launchers.py` (913 l), `store.py` (685 l), `works.py`, `checker.py`, `retro.py`,
  `repair_queue.py`, `claude_proc.py`, `interlocks.py`, `limits.py`, `worktrees.py`,
  `trial.py`, `db/migrate.py`, migrations 001/005/006; the tests that will change —
  `test_conductor.py` (1660 l), `test_repair_queue.py`, `test_properties.py`, `test_store.py`
  (mark_report_shown), `test_claude_proc.py`, `test_launchers.py`, `test_home_estate_fix.py`,
  `test_model_sql_sync.py`, `tests/tooling/selfheal/conftest.py`, `tests/test_selfheal_guards.py`,
  `tests/test_rule_guards_drift.py`, `tests/tooling/dry/test_size_ratchets.py`; the hooks the
  Execute stage will meet — `session-start.sh`, `rules-gate.sh`, `require-harden-marker.sh`.
  look-back: what I re-checked — that the design's own file list was complete; it was not
  (`test_properties.py` holds a fourth `batch_by_nonoverlap` consumer, C9), and reading
  `session-start.sh` is what exposed the undrainable-counter gap (C1). What I did NOT read in
  full and did not need: `miner.py`, `packages.py`, `seed_*.py`, `archive.py` — untouched by
  every task.
- [x] Step 2 (Skill checklist + audit trail): DONE — READ IN FULL: `python-idioms`,
  `error-handling-patterns`, `structured-logging`, `python-testing-strategies` (the four
  always-read), plus the File-Map matches `python-layered-architecture` (new modules),
  `python-design-patterns` (the callback-seam scheduler), `async-python-patterns` (TaskGroup +
  Condition + supervised heartbeat), `postgres-patterns` (migration + CHECK rebuild + jsonb),
  `test-quality` (the replacement hypothesis property). SKIPPED with proof, each recorded in
  the plan's §1 table: `python-performance`, `telegram-features`, `mock-telegram-server`,
  `redis-patterns`, `fastapi-patterns`, `docker-patterns`, `docker-networking-images`.
  look-back: `python-performance` was the only borderline skip — justified because the run's
  wall clock is Claude-subprocess-bound and the queue is ≤12 rows, which is exactly what the
  ready-queue task changes (scheduling, not data structures).
- [x] Step 3 (Best solution + codebase study): DONE — External-API ledger filled for seven
  surfaces, each PROVEN this session, not recalled: `systemd-run` (ran live: transient timer
  created, `--on-calendar` timezone trap found — the naive form resolved to 03:00 UTC, the
  zone-qualified form to the intended Kyiv instant; bare `systemctl` resolved to
  `/usr/bin/systemctl`; all probe units stopped), `selfheal-saturday.service/.timer`
  (`systemctl cat`), `os.kill(pid,0)` semantics, `classify_error` (read at
  `claude_banners.py:97-115`), `libs.core.timezone` (`timezone.py:12-18`), asyncpg store
  patterns, `git worktree list --porcelain`. Catalog check: ALL 13 `cards-*.md` shards +
  `dry/SKILL.md` + `docs/system/dry-registry.md` read in full; symbol shards deliberately not
  grepped (the registry's zone is `apps/`+`libs/`; no `tooling.*` row exists); nearest
  neighbours named and rejected with reasons (`libs.llm.engine.claude_pool`,
  `libs.flows.topic_turns`); reuse list recorded (`overlaps`, `merge_lock`, worktree removers,
  `classify_error`, `now_kyiv`). No library needed — every mechanism is stdlib + the existing
  engine. look-back: the systemd-run probe was the highest-value 3 minutes of the session; a
  naive ISO string would have shipped a retry 3 hours off, invisible until a live deferral.
- [x] Step 4 (Re-review the design): DONE — 13 gaps/ambiguities found and CLOSED in the plan's
  §3 Clarify log, none left open, none requiring a return to Design: the undrainable
  session-start counter (C1 — revises the design §4.5 self-review note with evidence the
  design did not have: `session-start.sh:14-15` counts `fixed` rows with NO run filter), five
  malformed jsonb metas the stamp would corrupt (C2), the test-shim's zero-token `error` mode
  colliding with `is_env_death` (C3), conductor.py already 86 lines over the house file cap
  (C4), the deferral helpers' home (C5), `did_something` never raising the flag on a deferred
  run (C6 — the design promised `report_pending=True` and nothing computed it), `insert_run`'s
  13 call sites (C7), the systemd timestamp form (C8), the fourth `batch_by_nonoverlap`
  consumer (C9), migration 007 free (C10), the phantom sweep's real scope — 3 rows, one of
  which is a pre-phase-2 pilot (C11), the verifier env-death check point (C12), preflight
  scope (C13). look-back: C6 and C1 are the two that would have shipped as silent defects —
  both were found by asking "what actually computes this promise?" rather than trusting the
  design's prose.
- [x] Step 5 (Write the plan): DONE — `superpowers:writing-plans` structure applied under the
  cycle's overrides (cycle path, no superpowers executor header, no end-of-plan question):
  context briefing + skill audit trail, norms & safeguards, clarify log, external-API +
  catalog ledger, 16-task graph with `[P]` marks, per-task files/interfaces/TDD steps/DoD/
  risk-rollback, a knowledge-sync task naming the harden template (T15) and the door-contract
  rule task naming its guards and the wording reader (T14), spec-coverage map, and a
  re-measure table for the numbers that age. look-back: I wrote the shift-left items INTO the
  tasks (typed signatures, Literal/frozenset closed sets, two extractions to stay under the
  ruff caps, structured events) rather than as a trailing checklist — Post-work should only
  have to confirm.
- [x] Step 6 (Self-verify the written plan): DONE — all 17 gate items answered PASS in the
  plan's `## Self-verify (gate — Plan)` block, including the eight named gates. Findings fixed
  during the pass: T1's constraint names promoted from guesses to VERIFIED (`\d runs` →
  `runs_status_check`, `runs_limit_hit_check`); T1 step 5's `test_model_sql_sync.py` claim
  replaced with the read fact (its parametrize covers artifacts+repairs only, never `runs`);
  T9's DoD count qualified by the malformed-meta interaction. Every path the plan cites was
  existence-checked in one sweep (27 paths, zero missing) and every cited line number was
  re-read. look-back: the RED-FIXTURES item is the one I had to be strictest about — two
  claims are proven by an actual run (the regex, live), the rest by naming the exact line that
  makes them impossible today; nothing was asserted red on vibes.
- [x] Step 7 (Test scope): DONE — the canonical command is `uv run pytest tests/` (testing.md
  §1); it is the plan's T16 gate, with tight per-task loops named per task
  (`uv run pytest tests/tooling/selfheal/... -q`). look-back: no enumerated subset is offered
  as "the" command anywhere in the plan.
- [x] Step 8 (Finish): DONE — self-verify block present and complete (no `- [ ]`); this
  ledger; hand-off updated via `dev-hand-off` with `NEXT: Execute`; backlog row updated; the
  finish commit closes the session. look-back: the plan asks the owner NOTHING (Plan-stage
  law) — the two owner-facing items (leg-B live precondition, the 551 pilot that evaporates)
  are written as an Execute STOP-condition and a chat findings row, not as questions.
  POST-REPORT: the owner read the findings table, asked twice what the 🟡 row meant, was shown
  both report shapes as literal chat mockups, and ruled «Б» — the catch-up is rendered in
  full, nothing collapsed into a counter. Applied to the plan (C14 + T9 DoD + T14's rule text
  and its guard), to the design §4.5 (its «compact tail» wording corrected in place) and to
  the hand-off's LOCKED block. look-back on the exchange itself: my first two explanations
  were abstract («режим отчёта», «сжатый хвост») and did not land; what landed was two literal
  mockups of the chat text. For a question about OUTPUT, show the output — do not describe it.
