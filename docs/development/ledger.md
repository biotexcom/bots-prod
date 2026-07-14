# Ledger — conveyor-2-group-engine (ф5а) PLAN session 2026-07-14

Deliverable: `docs/development/plans/2026-07-14-conveyor-2-group-engine-plan.md` (16 tasks — at the
map ceiling, design cut line applied: №11+№12 merged; №13 = one sync task; dry card rides T2).

## Step ledger
- [x] Step 1 (Read everything): DONE — read IN FULL: the phase design (519 lines) · parent design
  §4.18 + §5 grill · hand-off `conveyor-2-group-engine.md` · `docs/system/apps/doctor/verdict.md` ·
  `libs/flows/brain_dialog.py` (676) · `apps/doctor/features/dialog/{handlers,__init__}.py` ·
  `apps/lab/features/dialog/{handlers,__init__}.py` · `apps/lab/features/board/intake_batch.py` ·
  `libs/llm/engine/{claude_runner,claude_process_manager,redis_session_store,normalizer_surface}.py` ·
  `apps/potential/services/doctor_dispatch.py` · `apps/doctor/{config,mcp_tools}.py` ·
  `apps/doctor/services/{dialog_service,speakers,verdict_rights,topic_sweep_source}.py` ·
  `apps/doctor/repositories/case_repo.py` · `apps/doctor/adapters/doctor_link.py` ·
  `apps/doctor/providers/{operator,dialog}.py` · `libs/llm/mcp/registry.py` ·
  `libs/middleware/dialog/content_filter.py` · `libs/middleware/feature/topic_group_guard.py` ·
  `main.py` · `scheduled_jobs.py` · `libs/providers/__init__.py` · migrations (doctor/lab/023) ·
  `db/migrate.py` · test harnesses (`e2e_harness.py`, `tests/mock_server/helpers.py`, doctor
  dialog/confirm/verdict-E2E tests, lab dialog tests, `tests/libs/flows/conftest.py`,
  `test_libs_providers.py`, `test_doctor_dispatch.py`, `test_lab_sweep_job.py`,
  `test_brain_dialog_silent.py`).
- [x] Step 2 (Skill audit): DONE — READ: python-idioms · error-handling-patterns ·
  structured-logging · python-testing-strategies · async-python-patterns · telegram-features ·
  redis-patterns · postgres-patterns · python-layered-architecture · python-design-patterns ·
  mock-telegram-server · test-quality · dry (SKILL + cards-libs + cards-lab + registry + symbol
  shards) · dev-ai-brain · dev-hand-off · superpowers:writing-plans. SKIP with proof:
  fastapi-patterns (no route change), python-performance (no data-structure hot path — the group
  Telegram budget is owned by the untouched GroupSender), docker skills (no deploy/compose change),
  webapp/js/ios skills (no webapp surface). Full trail recorded in the plan.
- [x] Step 3 (Best solution + codebase study): DONE — External-API ledger verified at the
  INSTALLED packages (which dep · which source): aiogram 3.29.1 — `fsm/strategy.py`
  (CHAT_TOPIC → `(chat, chat, thread)`), `fsm/middleware.py` (isolation keyed by the same
  StorageKey), `fsm/storage/redis.py` (lock timeout 60), `filters/state.py` (StateFilter accepts a
  StatesGroup), `Bot.me()` cached — all printed via inspect this session; redis-py asyncio —
  rpush/lrange/ltrim/llen/expire/scan_iter/unlink signatures printed (LTRIM inclusive-range
  semantics pinned); claude-agent-sdk untouched (only the VALUE of `send()`'s first arg changes;
  keying read at `claude_process_manager.py:480–620`); no new pip dependency. RED probes run
  against live code: marker-split leak (PROBE1) + concurrent double-dispatch (PROBE2) both
  RED-CONFIRMED. Reuse: all dry card shards + registry + symbols read; the design's probe report
  cited (no new concept beyond it); `intake_batch` NOT-merged verdict carried to the new card.
  Enumerations grepped at HEAD: USER_IN_TOPIC (5 code sites) · group-shape StorageKey test
  fixtures · leave_claude_surface (9 call sites — the 12 h sweep gap confirmed and tasked) ·
  registry-method callers (5, complete) · citation codes (12 sites, keep-list resolved) · exactly
  7 unmarked E2E scenario modules · `applied == 39` count pin · `len == 10` libs-provider pin ·
  all 6 hand-assembled doctor-provider test containers already carry fakeredis Redis.
- [x] Step 4 (Design completeness re-review): DONE — a 30-item Clarify log in the plan closes
  every gap (runner return-type contradiction in design §4.2, rebuild-cap mechanics, capture
  identity under topic-shared dialogs, sweep memory clear, confirm-handler DI cap via
  `verdict_actor_for`, General slot-0, error-turn commit policy, …). No design flaw requiring a
  return to Design; the owner was asked NOTHING (Plan-stage rule).
- [x] Step 5 (Write the plan): DONE — `superpowers:writing-plans` invoked for structure (save
  path/executor overridden per dev-plan §5); plan carries context briefing + norms + clarify log +
  task graph + 16 TDD tasks (exact files, interfaces, failing tests with code, run commands with
  expected FAIL/PASS, pathspec commits) + enumerated knowledge-sync invocations + spec-coverage map.
- [x] Step 6 (Self-verify gate): DONE — all 16 items PASS in the plan's `## Self-verify` block;
  findings found AND fixed during the pass: Task 7's premature `speakers=` forward-reference
  removed (lands in T8), Task 11's test path pinned to
  `tests/apps/potential/services/test_doctor_dispatch.py`, Task 4's sweep test repointed to a NEW
  `tests/apps/doctor/scenarios/test_doctor_sweep_job.py` (tests/test_scheduled_jobs.py pins only
  cron triggers — verified), `_deps(...)` / `_routing_duty` shorthand expanded to full code.
- [x] Step 7 (Test scope): DONE — `pytest tests/` stated as the one canonical command
  (testing.md §1).
- [x] Step 8 (Finish): DONE — this ledger; hand-off updated to NEXT: Execute (Plan ticked with the
  work-commit hash, sections re-aimed); backlog row synced; 1 row appended to
  `docs/development/process-observations.md` this session (design signature-vs-prose mismatch);
  commits pathspec-scoped in the COMMIT command; the parallel session's dirty files never named.
