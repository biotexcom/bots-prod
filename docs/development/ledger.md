# f8c conveyor-2-lab-parity — Plan step ledger (2026-07-19)

## Step ledger
- [x] Step 1: DONE — read in full: CLAUDE.md + process.md (session start), the f8
  design `2026-07-17-conveyor-2-triage-buttons-design.md` (774 lines, whole file),
  the touched rules (logging, error-handling, handlers + handlers-potential,
  middleware, templates, database, testing, dependency-injection, timezone,
  dev-setup), and 30+ source/test files the phase rewires (intake_batch,
  lab_intake_service, intake_queue_poller, lab dialog runner/handlers, lab board
  handlers/templates/intake_render/render + doctor render, board_service,
  lab_link + adapter, doctor_link + adapter, relay_executor, delivery,
  topic_turns, observer_proposals(+protocols), delivered_refs, brain_dialog,
  topic_group_guard, files repo/capture/markers, media_albums, classifier,
  observer templates, both brains, lab snapshot/enums/repo, doctor config/case).
- [x] Step 2: DONE — skills READ in full: python-idioms, error-handling-patterns,
  structured-logging, python-testing-strategies, python-layered-architecture,
  python-design-patterns, async-python-patterns, telegram-features,
  postgres-patterns, test-quality, mock-telegram-server, dry (SKILL + all 4
  card shards). SKIPPED with proof (recorded in the plan's audit trail):
  redis-patterns (no new direct Redis usage — the FSM stash rides aiogram
  FSMContext), fastapi-patterns (no api/ routes), docker-patterns +
  docker-networking-images (no deployment change), python-performance (no hot
  path), tighten-types/try-except (Execute-time audit skills per dev-execute).
- [x] Step 3: DONE — External-API ledger: NO new library/SDK; every third-party
  surface cited at its shipped in-repo consumer site (aiogram send_media_group →
  `libs/telegram/media_albums.py:59`; ReplyParameters
  allow_sending_without_reply → `intake_batch.py:237`; delete_messages chunking
  → `_delete_dialog_screen`; pydantic Literal payloads — live probe P3; stamina
  retry_context → `lab_intake_service.py:512`; asyncpg jsonb codec —
  `libs/providers/infra.py::_init_connection`; Gemini classifier via
  `capture_and_classify` → `libs/files/capture.py:126`). Catalog check: all dry
  card shards read; reuse probe re-run (`--area apps/lab --area apps/doctor
  --area libs`, f8c concepts) → no neighbour beyond catalog components (0
  duplicate families in area); reuse/extract/not-merge verdicts in the plan.
- [x] Step 4: DONE — design completeness re-review: 20-item Clarify log written
  (outcome-reply POST semantics + poller idempotency, mig lab/009 need, reuse
  trigger + foreign-guard safety, glance-fork UNCLASSIFIED default, press-gate
  realization of the raise-side refusal, R4 origin object + duty-None edge,
  guard lab-scoping flag, caption handling, card-core identity table); one
  deliberate interpretation recorded (clarify 10); no design contradiction
  found — no return to Design; specs/manager-skill re-review outcome: the
  manager skill DOES need a touch (clarify 20 → plan Task 16).
- [x] Step 5: DONE — plan written:
  `docs/development/plans/2026-07-19-conveyor-2-lab-parity-plan.md` (16 tasks,
  per-task TDD steps + DoD + risk, spec-coverage map, superpowers:writing-plans
  structure with the dev-cycle overrides; zero Cyrillic).
- [x] Step 6: DONE — self-verify gate run in main context: all 16 items PASS in
  the plan's `## Self-verify (gate — Plan)` block; mechanical checks run
  (Cyrillic grep = 0 hits; placeholder grep = 0; Task-ref/clarify-ref
  cross-check; code snippets ≤88 cols); RED probes P1/P2/P3 executed live
  (outputs quoted in the plan); 3 findings fixed inline (duty-None girl-bound
  edge, Task 2 kwargs wording, Task 1 RED-evidence ordering).
- [x] Step 7: DONE — test scope pinned: `pytest tests/` is the one canonical
  command (testing.md §1), stated in the plan's global constraints and the
  Task 16 gate.
- [x] Step 8: DONE — this ledger + hand-off update (NEXT: Execute) + backlog row
  sync + pathspec commits (hashes recorded in the hand-off checklist).
