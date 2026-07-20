# f9 conveyor-2-questions — Plan step ledger (2026-07-20)

## Step ledger
- [x] Step 1 (read everything): DONE — design `e72bd032` in full (§0–§7) + protocol
  memory + `docs/system/apps/doctor/observer.md` + 25+ source/test files read whole:
  `observer_proposals.py` (978 ln), `mcp_tools_decision.py`, `decision_rights.py`,
  `board_service.py` (1082 ln), `snapshot.py`, `dialog_service.py`,
  `mcp_producer_tools.py` (1550 ln), `program_age_block.py`, `doctor_link.py`
  (adapter + port), `case_repo.py`, `doctor_sink.py`, `doctor_history.py`,
  doctor-dialog `handlers.py` (812 ln), `llm/mcp/registry.py`, `board/render.py`,
  `board_card.py`, `main_card.py` (render + templates), `track_line.py`,
  `track_b_doctor_1st_line.py`, `track_b_stage_view.py`, `idle_line.py`,
  `list_view.py`, `fold.py`, `card_service.py`, `card_data.py`, `list_page.py`,
  `advisor_context.py` (renderers + `_blocks_part`), `inbox_items.py`,
  `intake_queue_poller.py`, `enums.py`, `expected_line.py`, `case.py`,
  `group_sender.py` signatures, `card_ops.py`, `test_brain_contract.py`,
  `test_gate_cause_popup_drift.py`, both brain bundles + all project rules.
- [x] Step 2 (skill audit): DONE — READ: `python-idioms` · `error-handling-patterns` ·
  `structured-logging` · `python-testing-strategies` · `python-layered-architecture` ·
  `python-design-patterns` · `telegram-features` · `postgres-patterns` ·
  `test-quality`. SKIPPED with proof (plan §1 trail): `async-python-patterns` (no new
  task lifecycle — all new async paths are sequential awaits in existing seams),
  `redis-patterns` (no new Redis state), `fastapi-patterns` (no api/ routes),
  `python-performance` (no hot path — O(events) fold like the 11 siblings),
  `docker-patterns`/`docker-networking-images` (no deployment change). `context7`:
  N/A — no task names a new external library (plan §3 ledger).
  `tighten-types`/`try-except` = Execute-time audit skills.
- [x] Step 3 (best solution + reuse): DONE — External-API ledger filled: NO new
  dep; aiogram surface pinned (`group_sender.py:125/236/260`, `edit_forum_topic` at
  `board_service.py:724`) + mock parity `tests/mock_server/README.md:17`; asyncpg
  `$1`+jsonb codec proven at existing sites. Catalog: `cards-libs-flows.md`,
  `cards-libs.md`, `cards-lab.md`, `cards-libs-llm.md` + `dry-registry.md` + the
  4 touched symbol shards read; reuse rides the design's probe report (no new
  concepts → no re-run). Six RED probes run live against HEAD and logged in plan §3.
  No file moved → no relocation grep needed.
- [x] Step 4 (design completeness re-review): DONE — no gap requiring a Design
  amendment; 14 clarify-log entries resolved at plan level INSIDE the locked
  decisions (cascade placement, `ToolContext.proposal_id` for the §4.6-2 group_key,
  `question_glyph` snapshot field, header upgrade at dispatch, scene detection,
  inbox message ids); zero owner questions (standing rule).
- [x] Step 5 (write the plan): DONE — `superpowers:writing-plans` invoked (structure
  only; dev-plan overrides applied) →
  `docs/development/plans/2026-07-20-conveyor-2-questions-plan.md`: 16 tasks
  (T14 = the owner-directed lab-poller dedup, design row 17), per-task failing
  test → FAIL → impl → PASS → commit, spec-coverage map with grill rows.
- [x] Step 6 (self-verify): DONE — all 16 gates walked with todos; findings fixed
  (test-path pins via ls/grep, `_CLINICIAN_RU` scope, NEW-row list edge, concrete
  changed-set mypy command); `## Self-verify (gate — Plan)` block appended — every
  item PASS or N/A with proof.
- [x] Step 7 (test scope): DONE — `pytest tests/` is the one canonical command
  (testing.md §1), enforced as plan T16 step 1 with evidence-paste requirement.
- [x] Step 8 (finish): DONE — this ledger + plan committed first (work commit), then
  hand-off re-aimed at Execute (`NEXT: Execute`) + backlog row Status sync, explicit
  pathspecs, separate add/commit calls.
