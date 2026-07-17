# Ledger — conveyor-2-press-protocol (f8a) Plan session, 2026-07-17

## Step ledger
- [x] Step 1: DONE — read IN FULL: the f8 design (`2026-07-17-conveyor-2-triage-buttons-design.md`),
  the hand-off, both dialog handlers + runners + `__init__`s, decision/verdict rights,
  relay_executor, board_service, dialog_service, observer_proposals, brain_dialog,
  topic_turns, mcp_tools_observer, doctor_sink, scheduled_jobs + scheduler, doctor board
  `__init__`, templates (observer/topic_group/claude_banners), lab_partners_repo,
  mig conduit/007, tests (test_decision_rights, test_confirm_commit,
  test_brain_contract, the migrate count pin), specs (observer.md, verdict.md,
  topic-turns.md, doctor logging-events.md), the brain bundle (CLAUDE.md +
  1-observer.md), PLAYBOOK + probes 02/04/05/06/07/08, the verbatims memory, backlog.
- [x] Step 2: DONE — READ: python-idioms, error-handling-patterns, structured-logging,
  python-testing-strategies, telegram-features (+`references/messages.md` delete
  matrix, `references/callback-queries.md` 200-char toast limit), postgres-patterns,
  redis-patterns, async-python-patterns. SKIPPED with one-line proof each in the
  plan's audit trail: python-layered-architecture (no new module),
  python-design-patterns (no new hierarchy), python-performance (no hot path),
  fastapi-patterns (no routes), test-quality (thin gates; parametrized units
  instead), mock-telegram-server (no new Telegram API method), docker-* (no
  deployment change).
- [x] Step 3: DONE — External-API ledger deps verified: aiogram/Bot API (delete
  permission matrix — bot-own group messages any age; toast ≤200 chars — both from
  the telegram-features references), APScheduler (`libs/scheduler/scheduler.py`
  ScheduledJob + live cron rows as the exact shape), redis-py (SET/GET +
  the shipped `scan_iter` queue code + redis-patterns), asyncpg (additive ALTER +
  `payload->>` existence check per postgres-patterns + mig 007 precedent). No new
  pip dependency → no consumer-shape probe owed. Reuse: cards-libs.md +
  cards-lab.md + dry-registry + the naming glossary read; verdict
  extend-not-invent; the design's in-doc probe report covers every f8a concept
  (no re-run).
- [x] Step 4: DONE — design completeness re-review closed 12 ambiguities in the
  plan's Clarify log (press-actor shape · voiced rename · NULL-column fallbacks ·
  clarify-row ◀ · human ids inside `dialog_msg_ids` · lab commit shape · heartbeat
  home · first-failure page routing · outdated-press detection · attachment
  residual · press-error classification · dead `verdict_actor_for`); no owner
  question needed (Plan asks nothing).
- [x] Step 5: DONE — plan written:
  `docs/development/plans/2026-07-17-conveyor-2-press-protocol-plan.md` — 16 tasks
  (the design cap), superpowers:writing-plans structure under the dev-plan
  overrides, zero Cyrillic (`grep -c -P '[Cyrillic]'` = 0).
- [x] Step 6: DONE — self-verify gate run in main context; RED probes executed
  against live code (one `uv run python` sweep — every planned new
  symbol/branch asserted ABSENT, output "ALL RED PROBES CONFIRMED"); findings
  fixed before the gate block was written (2 stale T14→T15 cross-refs, the
  positional `delete_messages` call shape, 2 test-home hedges turned into facts,
  the `is_clinic_member` service seam); `## Self-verify (gate — Plan)` appended —
  all 16 items PASS, none N/A-abused.
- [x] Step 7: DONE — test scope = `pytest tests/` (the one canonical command) in
  the plan's Global constraints; per-task tight-loop commands named per task.
- [x] Step 8: DONE — this ledger; hand-off ticked with the plan work commit and
  re-aimed at Execute; backlog row synced to NEXT: Execute; stage and commit run
  as SEPARATE Bash calls with explicit pathspecs (parallel-session sweep guard) +
  `git show --stat` verification.
