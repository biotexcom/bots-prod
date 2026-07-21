# Ledger — selfheal ф1 Plan session (2026-07-21)

## Step ledger
- [x] Step 1: DONE — read IN FULL: the design (`2026-07-20-selfopt-bootstrap-design.md`, all
  397 lines incl. D25/D29/D30 + §3 inventory), hand-off `selfheal.md`, backlog «### selfheal»,
  retro `retro-reports/2026-07-18.md` §§1–15 (П seed content), main-checkout seeds
  `others/audit/2026-07-18-estate.md` + `others/audit/rule-guards-report.md` +
  `others/retro_speed_mine.py` + `others/hooks-proposal/*` (3 files), and the touched source:
  `db/migrate.py`, `tests/libs/test_migrate_fresh_db.py`, `tests/conftest.py` (worker_db_url /
  PG_TEST_NS), `tests/boundary_helpers.py:52`, `.claude/settings.json`,
  `.claude/hooks/{require-harden-marker,session-start,dev-ledger-gate,require-selfverify}.sh`,
  `libs/providers/infra.py:20`, `.gitignore`, `.env.test`.
- [x] Step 2: DONE — skills READ IN FULL: python-idioms · error-handling-patterns ·
  structured-logging · python-testing-strategies · postgres-patterns · async-python-patterns ·
  python-layered-architecture. SKIPPED with proof (recorded in the plan's audit trail):
  telegram-* (zero aiogram code in ф1), redis-patterns (no Redis), fastapi-patterns (no api/),
  docker-* (no compose change), python-performance (no hot path), test-quality (thin
  CRUD/scripts per its own "when NOT"), python-design-patterns (no new hierarchy — store
  mirrors `libs.llm.capture.repo`), webapp-*/js-* (no frontend), doc-authoring dev-* skills
  (no spec/brain/manager-skill ships — spec is ф4 by D27.5).
- [x] Step 3: DONE — External-API ledger verified per dep: Claude Code hooks incl. ConfigChange
  matchers+blocking, PreCompact/SessionStart contracts → official docs
  `code.claude.com/docs/en/hooks` (WebFetch 2026-07-21); `cleanupPeriodDays` 30-day default →
  `code.claude.com/docs/en/settings`; session-record JSONL shape → live-file probes (assistant
  `timestamp` field, usage keys; 866 records back to 2026-06-27); asyncpg 0.31 surface → live
  repo cites (`db/migrate.py:43-136`, `test_migrate_fresh_db.py:40-54`, `infra.py:20`);
  stdlib unicodedata → runnable category probe (8 codepoints) + estate scan (clean); psql peer
  auth → live probe (`psql -d bots_dev -tAc 'select 1'` → 1); git-tracked settings.local.json →
  `git ls-files` probe. Catalog: ALL 4 dry card shards + registry outline + glossary read; no
  `docs/system/dry-symbols/` shard exists for tooling/ (shard list probed). Reuse probe RE-RUN
  for plan-new concepts → `others/research/reuse-probe-f1-plan-2026-07-21.txt` (208 lines, no
  estate-maintenance neighbour).
- [x] Step 4: DONE — design re-review produced the plan's Clarify log 1–15, all closed
  in-plan from design text (no owner questions needed — Plan asks nothing): incl. the
  lease-index-vs-multiple-findings conflict (resolved: leases are ф3 per D30), doors initial
  state (closed/construction per D27.2), sha-manifest scope (tracked files only).
- [x] Step 5: DONE — plan written to `docs/development/plans/2026-07-21-selfheal-f1-plan.md`
  (15 tasks, TDD, full DDL + module code + behaviour contracts + staged-batch mechanics;
  `superpowers:writing-plans` invoked with the cycle's overrides).
- [x] Step 6: DONE — self-verify ran (16 gate lines, all PASS/N-A in the plan's
  `## Self-verify (gate — Plan)` block); findings fixed at source: 29→28 seed-row count
  (Tasks 5+7), T9 snippet artifact removed, ERROR-SURFACING wording normalized. Placeholder
  scan + 8-keyword scan green (grep evidence in session).
- [x] Step 7: DONE — test scope pinned in the plan's Global constraints: tight subsets while
  iterating, full `pytest tests/` at Task 15 + dev-execute checkpoints (`testing.md` §1).
- [x] Step 8: DONE — this ledger; hand-off updated to NEXT: Execute + backlog row synced;
  work commit then hand-off commit (separate stage/commit calls per `require-selfverify.sh`
  bypass guard).
