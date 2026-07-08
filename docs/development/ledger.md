# Step ledger — conveyor-1-fix-2b (Plan session, 2026-07-08)

Prior ledger (fix-2b Design) is in `git log` (`957d214b`). This session: `dev-plan`
steps §1–§8. Deliverable: `docs/development/plans/2026-07-08-conveyor-1-fix-2b-plan.md`.

## Step ledger
- [x] Step 1 (read everything): DONE — read IN FULL: design `2026-07-08-conveyor-1-fix-2b-design.md`, seed `2026-07-07-conveyor-1-fix-2-design.md` §4.6–4.11, hand-off, backlog row (`backlog.md:61`); source: `normalizer_surface.py`, `document_reader.py`, `libs/providers/vision.py`, `libs/vision/reader.py`+`errors.py`, `libs/files/{repo,model,capture}.py`, `libs/models/enums.py`, `apps/lab/services/{slotting,lab_intake_service}.py`, `apps/lab/repositories/lab_repo.py`, `apps/lab/models/{enums,snapshot}.py`, `apps/lab/features/board/{templates,intake_render}.py`, `libs/llm/mcp/tools/read_file.py`, migrations `call_bot/019–021` + `lab/001–006` + `conduit/001`; tests: all 3 normalizer test files, `test_document_reader.py`, `test_slotting.py`, `test_templates.py`, `test_intake_render.py` (targeted), `test_lab_intake_service.py` + its conftest, `test_lab_repo_intake.py`, root `tests/conftest.py` (template/cleanup mechanics), all 6 §4.4 seed sites verbatim, `handlers.py` mime origin.
- [x] Step 2 (skill audit): DONE — READ: python-idioms · error-handling-patterns · structured-logging · python-testing-strategies · postgres-patterns (+`references/performance.md` expression-index rule) · python-layered-architecture · python-design-patterns; SKIM: test-quality; SKIP with proof: async-python-patterns · telegram-features · mock-telegram-server · redis-patterns · fastapi-patterns · python-performance · docker-* · claude-api · dry (dir absent). Full trail with reasons = plan «Skill audit trail».
- [x] Step 3 (best solution + reuse + External-API ledger): DONE — reuse: `LlmProvider` StrEnum as the route's reader key, `dataclasses.replace` pattern, `_t` bilingual line, the existing verdict/trail/event atomic mechanism, `idx_files_hash` (conduit/001); ledger deps verified (which dep · which source): asyncpg/PG — DDL ×2 + guard-lookup `EXPLAIN` run live on `bots_dev` in ROLLED-BACK txns this session; Claude CLI `"sonnet"` alias — shipped `ClaudeModel` Literal + owner's live TEMP edit serving the producer dialog since 2026-07-07; Pydantic additive JSONB — repo precedent (`snapshot.py` `collected_reported`/`ref_version`); test-template rebuild — `tests/conftest.py:128-146` read; google-genai/stamina/aiogram — untouched by the phase. No NEW external lib adopted → nothing for a context7 sweep (every named dep is already-shipped in-repo usage, unchanged).
- [x] Step 4 (design re-review): DONE — gaps closed as plan clarify-log C1–C11 (extra opus-named test files · capture-time send fetch · started-log placement · provider-keyed both-down axis · spec-sync list extended · hand-off's nonexistent `docs/system/libs/intake.md` corrected to `docs/system/apps/lab/intake.md`); no design contradiction → no return to Design.
- [x] Step 5 (write the plan): DONE — `superpowers:writing-plans` invoked; 8 dependency-ordered tasks ([P] marked), full code in every TDD step, coverage map, norms, clarify log; project overrides applied (path `docs/development/plans/`, no execution-choice question — recorded observation row 2026-07-07 covers the conflict).
- [x] Step 6 (self-verify gate): DONE — all 16 items walked with fresh eyes; 2 defects found and FIXED (Task 1 Step 2 wrong expected-red count 3→2 — the renamed grep test already passes against the TEMP edit; Task 4 Files ambiguity on the parse-test home); `## Self-verify (gate — Plan)` block appended, all seven hook-named gates present.
- [x] Step 7 (test scope): DONE — full `pytest tests/` mandated at Task 8 (cross-cutting: libs + models + two apps); per-task runs name explicit paths incl. `tests/apps/lab/` (testing.md §1 fast trio predates lab — already-recorded observation, fix-1 Plan row).
- [x] Step 8 (finish): DONE — this ledger; hand-off updated (`NEXT: Execute`), backlog row synced; work commit then hand-off commit (hashes in the hand-off checklist).

Probe evidence this session: `uv run pytest` on the 3 normalizer test files →
`4 failed, 15 passed` (exactly the design's red set); `psql bots_dev` — lab_partners
columns listed (board_topic_id NOT NULL, general_topic_id nullable, panel already
dropped); `CREATE INDEX` (lab/007 shape) and `ALTER TABLE … DROP COLUMN ×2` (022 shape)
executed in ROLLED-BACK transactions; guard-lookup SQL `EXPLAIN` accepted by the
planner. Working tree keeps the owner's uncommitted `normalizer_surface.py` TEMP edit —
untouched this session (Execute Task 1 legalizes it).
process-observations appended this session: 0 — honest zero; the one candidate
(writing-plans vs project cycle) is already recorded (row «2026-07-07 fix-2 Plan
rule-conflict»).
