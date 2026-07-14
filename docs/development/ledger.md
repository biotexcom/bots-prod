# Dev-cycle ledger — conveyor-2-core (ф4) · Plan stage · 2026-07-14

## Step ledger
- [x] Step 1 (Read everything): DONE — read in full: phase design (591 lines) · parent
  slices §4.1/§4.4/§4.5/§4.6/§4.8/§4.10/§4.11/§4.15/§4.16/§4.23-A/§5 · mirror sources
  (`send_service.py`, `board_service.py`, lab board `__init__.py`, `render.py`,
  `card_ops.py`, `providers/lab.py`, `topic_sweep_source.py`, `scheduled_jobs.py`,
  `main.py` wiring blocks) · trigger/seam sources (`lab_sink.py`, `libs/lab_link`,
  `apps/lab/adapters/lab_link.py`, `lab_intake_service.py:190-249`, `libs/files/model.py`
  + `repo.py`, `topic_service.py`, `group_sender.py`) · touched potential code
  (`compute_doctor_1st/2nd` + state models, `track_b_*` renders, `analysis_templates.py`,
  `advisor_context.py`, `detailed_rows.py`, `summary_tables.py`,
  `mcp_producer_tools.py::_run_close_send`, `enums.py`, `candidate_event.py`,
  `priority.py`, `full_text_block.py`) · `snapshot.py`/`panels.py`/`mcp_tools.py` ·
  `topic_group_guard.py` · `db/migrate.py` · `test_migrate_fresh_db.py` · mock
  `media.py` · `e2e_harness.py` · mock `client.py` drain.
- [x] Step 2 (Skill checklist): DONE — READ in full: python-idioms ·
  error-handling-patterns · structured-logging · python-testing-strategies ·
  python-layered-architecture · python-design-patterns · async-python-patterns ·
  telegram-features (+`references/messages.md` media groups) · postgres-patterns ·
  mock-telegram-server · test-quality · dry (+ dry-registry + symbol shards). SKIPPED
  with proof (plan §1 audit table): redis-patterns (D2 adds zero new Redis state) ·
  fastapi-patterns (no api/ path touched) · python-performance (no hot path) ·
  docker-patterns/docker-networking-images (no deploy change) · context7 (superseded by
  the installed-package probe).
- [x] Step 3 (Reuse + external APIs): DONE — External-API ledger deps verified:
  **aiogram 3.29.1** probed on the INSTALLED package (`send_media_group` signature ·
  `InputMediaDocument` fields · `BufferedInputFile`/`FSInputFile` · `send_video`
  InputFileUnion — plan §2), errors/limits from the telegram-features skill + the
  GroupSender source; mock `sendMediaGroup` route verified
  (`tests/mock_server/methods/media.py:169`). No other new external surface (BlobStore
  internal). Catalog checked + reuse probe RE-RUN 2026-07-14 → 0 duplicate families in
  area, verdict = design's (plan §3). Blast-greps: sink constructors (2 test files, kept
  valid via default arg C14) · container sites (`main.py:410`, `e2e_harness.py:218`) ·
  fresh-db count (`test_migrate_fresh_db.py:77`) · 🤰👶 test sweep. Relocation grep N/A —
  the phase moves/renames no file.
- [x] Step 4 (Design re-review): DONE — every `candidate_events` consumer grepped and
  mapped (folds / advisor / reports / unseen-skip / registries); gaps closed in the
  Clarify log: C1 duty discriminator, C2 slot files tuple, C3 pack-of-1, C16 slots on
  DispatchResult, C17 composer-owned ≤10; EventType-coercion ordering constraint recorded
  (`candidate_event.py:23`). No design flaw found — no return to Design needed.
- [x] Step 5 (Write plan): DONE — `docs/development/plans/2026-07-14-conveyor-2-core-plan.md`
  per superpowers:writing-plans (dev-plan overrides applied: save path, no subagent
  header, no end question): **18 tasks = the owner ceiling exactly**, context briefing,
  norms, clarify log C1–C17, dependency graph, spec-coverage map (design §3 №1–16 + grill
  constraints → tasks, no orphans), knowledge-sync task enumerating `dev-system-spec` ·
  `dev-manager-skill` · `dev-ai-brain` (N/A, recorded).
- [x] Step 6 (Self-verify gate): DONE — fresh-eyes pass; findings FIXED before ticking:
  T14 payload-slots resolution rewritten (C16) · pack ≤10 moved to the composer (C17) ·
  `detailed_rows` handler pinned to the real `_open`/`_seen_doctor_1st` API
  (grep-proven: `_seen_doctor_2nd` does NOT exist) · stale cross-refs corrected.
  RED fixtures PROVEN by running probes against live code: T4 finding-gate (a blood slot
  with `has_finding` yields an entry today → True) · T16 header («Отклонения» absent
  today → True). `## Self-verify (gate — Plan)` block appended — 16/16 PASS or N/A.
- [x] Step 7 (Test scope): DONE — `pytest tests/` canonical; baseline run 2026-07-14:
  **6384 passed, 1 xfailed, 26.03s**.
- [x] Step 8 (Finish): DONE — this ledger; plan committed first (hash into the hand-off
  checklist), hand-off re-aimed at NEXT: Execute, backlog row synced; commits by explicit
  pathspec (stray dry-4 files `2026-07-10-dry-4-research-brief.md` + `kpi.json` excluded).
