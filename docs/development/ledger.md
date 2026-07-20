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

## Step ledger — Execute (f9 conveyor-2-questions, 2026-07-20)

- [x] Step 1 (start, `superpowers:executing-plans`): DONE — plan + design read in
  full; 16 todos created; `git log` checked for already-done tasks (none — the
  phase started at `652a09d4`, Plan-close).
- [x] Step 2 (per-task TDD): DONE — every task ran failing test → FAIL evidence →
  minimal impl → PASS → commit. Commits `197a1675` (T1) · `220bca98` (T2) ·
  `21104be8` (T3) · `9098d887` (T4) · `7209454b` (T5) · `d967e892` (T6) ·
  `dc77491f` (T7) · `ec4fad1d` (T8) · `82352fc5` (T9) · `08efaee4` (T10) ·
  `d2e02460` (T11) · `afb2119d` (T12) · `80a86190` (T13) · `3249b602` (T14) ·
  `895d9a04` (T15) · `66fe750b` (T16). Two RED proofs that could not be observed
  before the impl existed were established by REVERTING the impl and re-running
  (T3 adapter, T6 sink) — both `AttributeError`, impl restored byte-identical.
  Domain skills read per file touched; `context7` N/A (no new library).
- [x] Step 3 (verify before done): DONE — every proving command run FRESH, FULL and
  UNPIPED. Final: `pytest tests/` → **7357 passed, 1 xfailed** (~23 s).
- [x] Step 4 (checkpoint commits): DONE — one small single-purpose commit per task
  (list above), explicit pathspecs, staging and committing in SEPARATE calls.
- [x] Step 5 (divergence): DONE — three plan divergences STOPPED and amended the
  PLAN first, each committed before the code: (a) `c63d4ba4` — T1 must ship the
  doctor-brain section (the enum-driven contract pin makes «enum without brain
  text» impossible); (b) the `ask_question` 9-kwarg signature → the frozen
  `QuestionAsk` payload (the noqa ratchet is shrink-only); (c) the same for the
  15-arg `pre_entry_decision` → `PreEntryRuling`. Three further in-flight
  corrections are recorded in their commit messages: the plan's DOCTOR_MESSAGE
  advisor renderer did not exist (added, previous output pinned by a test); the
  plan's stop-popup routing (`dif_cause or "rejected_stop"`) was WRONG — a program
  cause masks the stop cause, so `_stop_cause` reads the stop itself; the question
  line uses the shared `format_day_month_short` («20 июл.»), the design's «20 июля»
  being prose illustration.
- [x] Step 6 (self-audit): DONE — `tighten-types` (→ `_commit_question_ruling`
  takes `ToolSignals`, not `Any`) and `try-except` (→ the dispatch re-title no
  longer swallows every `TelegramBadRequest`; only the two «not modified»
  spellings stay quiet, per the `send_service.py:278-284` precedent — a real bad
  request now reaches the error topic), committed `9a0415b3`. NOT a mechanical
  move → `/prove-pure-move` N/A. Doc skills invoked: **`dev-ai-brain`** (before
  every brain edit — `ai/surfaces/doctor-operator/.claude/rules/1-observer.md` +
  `CLAUDE.md`; `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` +
  new `9-responsibility-map.md`), **`dev-system-spec`** (new
  `docs/system/apps/doctor/questions.md` + f9 sections in `observer.md`,
  `main-card.md`, `track-b.md`, `list.md`, `producer-dialog.md`, both
  `logging-events.md`, `events-catalog.md`), **`dev-manager-skill`** (new
  `ai/surfaces/qa-assistant/potential/skills/potential-doctor-questions/SKILL.md`,
  UZ strings grepped verbatim from code).
- [x] Step 7 (finish): DONE — this ledger, then the hand-off (`NEXT: Post-work`)
  + backlog row, committed with explicit pathspecs.

**T16 gate evidence (pasted, not claimed):**
- `pytest tests/` → `7357 passed, 1 xfailed, 83 warnings in 22.61s`
- `mypy --strict` over the FULL changed set (66 files, `197a1675^..HEAD -- '*.py'`)
  → `Success: no issues found in 66 source files`
- `ruff check` over the same set → only `test_s23a_button_system.py:50 PLR0913`,
  PROVEN pre-existing (it fires on the pre-f9 revision of that file too);
  `ruff format` → all 66 formatted.
- Mock parity → every method the f9 surfaces call (`send_message`, `send_photo`,
  `send_document`, `edit_message_text`, `edit_message_caption`,
  `edit_forum_topic`, `pin_chat_message`) is already served by
  `tests/mock_server/server.py`. No new Telegram method.
- Drift-locks green: gate-cause↔popup, FACTS-kind vocabulary, brain contract,
  content-filter, cancel-StateFilter (67 passed).
- `bash tooling/dry/check.sh` → `jscpd gate: 85 pairs, 0 new, 0 healed`,
  `symbols ratchet: OK (0 new undocumented)`, `== dry gate: GREEN ==`.
