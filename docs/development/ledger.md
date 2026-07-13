# Dev-cycle ledger — conveyor-2-capture (ф2) · Plan stage · 2026-07-13

Artifact: `docs/development/plans/2026-07-13-conveyor-2-capture-plan.md` (commit `4d0e4374`).

## Step ledger
- [x] Step 1 (Read everything): DONE — hand-off + ф2 design (460 ln, in full) + parent §4.20/
      §4.23-A + rules (process/DI/database/error-handling/logging/testing/handlers auto-loaded)
      + source in full: `claude_process_manager.py` (517), `brain_dialog.py` (563),
      `claude_runner.py` (235), `mcp/{registry,server}.py`, `lab_intake_service.py` (1074),
      `producer_dialog.py` (558), `lab/features/dialog/handlers.py` (317),
      `mcp_producer_tools.py` (1298), `apps/{potential,lab,qa}` + `libs` providers,
      `libs/{files,llm/usage}.py` precedents, `002_llm_usage.sql`, `test_no_project_import.py`
      + `boundary_helpers.py`, `e2e_harness.py`, engine/frame/server test harnesses.
- [x] Step 2 (Skill audit): DONE — READ in full: python-idioms · error-handling-patterns ·
      structured-logging · python-testing-strategies · python-layered-architecture ·
      python-design-patterns · async-python-patterns · postgres-patterns · python-performance ·
      test-quality · mock-telegram-server · dry (cards+ladder+glossary) ·
      superpowers:writing-plans (invoked). SKIPPED with proof (in plan §Skill audit):
      telegram-features / redis-patterns / fastapi-patterns / docker-* / context7 (no new
      external surface). tighten-types/try-except = Execute-time.
- [x] Step 3 (Best solution + reuse): DONE — External-API ledger in the plan: asyncpg (the one
      new SQL surface — no-op-update upsert RETURNING, max(seq), first-wins close, `||` merge,
      UniqueViolationError — proven by LIVE probe on the test PG :5433 scratch DB
      `plan_probe_f2`, 2026-07-13, all six outputs as expected) · asyncio 3.13 Queue.shutdown
      (skill+stdlib) · hashlib/uuid (stdlib, repo-exercised) · Dishka (repo patterns) ·
      claude_agent_sdk (NO new surface). Catalog: dry cards + registry + libs shard checked;
      nearest `libs.llm.usage`/`libs.files.repo`/`normalizer_surface` = precedents not homes
      (design probe report cited); one Plan-added symbol `party_for_surface` named by glossary.
      No new libraries; no relocations.
- [x] Step 4 (Design re-review): DONE — three internal gaps found and closed as plan clarify
      7/8/12 (per-turn open() reuse contract; composite (surface, dialog_key) registry key —
      lab send_id vs telegram-id collision class; lab confirm closes via leave, not
      confirm_turn) + clarify 10 (automint close on early generator exit). None contradicts a
      LOCKED decision (O3 delegated seam mechanics); no return-to-Design needed.
- [x] Step 5 (Write the plan): DONE — `superpowers:writing-plans` structure with cycle
      overrides (path/no-header/no-question); 12 tasks (≤16 hatch), full TDD steps, context
      briefing, norms, 18-item clarify log, spec-coverage map. Committed `4d0e4374`.
- [x] Step 6 (Self-verify): DONE — all 15 gate items walked; findings fixed inline (Task 6
      handler-access idiom replaced with the proven monkeypatch-capture idiom from
      `test_server.py:68–90`); `## Self-verify (gate — Plan)` block appended, every item
      PASS/N/A with proof.
- [x] Step 7 (Test scope): DONE — plan pins `pytest tests/` as the canonical green command
      (testing.md §1); per-task tight loops narrowed only for the edit cycle.
- [x] Step 8 (Finish): DONE — this ledger; hand-off ticked Plan `4d0e4374` + re-aimed at
      Execute; backlog row synced; committed (pre-authorized).
