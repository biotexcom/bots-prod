# Hand-off — libs/ reorganization (layout A)

**Backlog row:** `docs/development/backlog.md` → §infra → "REPO-ARCH: libs/ reorg".
**Design:** `docs/development/plans/2026-06-29-libs-reorg-design.md` (READ FIRST — complete spec).
**Plan:** `docs/development/plans/2026-06-29-libs-reorg.md` (READ — 7 batch-tasks, zero-context).

## 4-stage checklist
- [x] **Design** — `docs/development/plans/2026-06-29-libs-reorg-design.md` · commit `411c3fe1`
- [x] **Plan** — `docs/development/plans/2026-06-29-libs-reorg.md` · commit `25ca216c`
- [ ] **Execute**
- [ ] **Post-work** — `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`

## WHAT this phase is
Pure refactor-move of `libs/` into pragmatic layout **A**. **Zero behaviour change.** First slice of the broader repo restructure (apps/ · ai/ · scripts/ · docs/ come as separate later phases — OUT of scope here).

## LOCKED decisions
- Layout **A (pragmatic)**: keep familiar flat names `models/ templates/ providers/ scheduler/ repositories/ middleware/ flows/ api/`.
- New groupings: **`core/`** (dissolves `common/` + 6 root files incl. `i18n.py`), **`llm/`** (= `engine/` [was `services/claude_*`] + `mcp/`), **`reporting/`** (= `services/report_builder` + `excel/workbook` + `common/report_window`).
- Engine folder = **`llm/`** (NOT `ai/` — repo-root `ai/` is the later brain-bundle phase; distinct names avoid confusion).
- **`reporting/` stays in `libs/`** (2 consumers: potential + QA).
- **`i18n.py` → `core/i18n.py`** confirmed (largest churn: 229 files).
- `common/`, `services/`, `excel/` packages disappear. **No compat shims** — rewrite every import site.

## SCOPE of next step (Execute)
Execute the 7 batch-tasks in `docs/development/plans/2026-06-29-libs-reorg.md` IN ORDER, in a fresh
main-context session (NO subagents — Execute work is main-context only). Each task is self-contained:
`git mv` modules → grep-driven import rewrite (recipe in the plan's "Norms") → mirror-move tests →
re-point any drift-lock → green FULL suite + grep==0 → commit. Order is LOCKED: **core/ first**, then
telegram/ · topics/ · llm/engine/ · llm/mcp/ · reporting/, then cleanup (Task 7: delete emptied
`common/ services/ excel/` + edit 4 rule files + final acceptance greps).

## READ-FIRST (Execute session)
1. `docs/development/plans/2026-06-29-libs-reorg.md` — THE plan: Norms (canonical move recipe — read it,
   every batch parameterizes it), Clarify log, Tasks 1–7 with literal `git mv`/`sed`/`grep`/`pytest`
   blocks, spec-coverage map.
2. `docs/development/plans/2026-06-29-libs-reorg-design.md` — move table §5, target tree §4, rule edits §8.
3. `.claude/rules/process.md` + the `dev-execute` skill — TDD + commit-each-green-task discipline.

## GOTCHAS (verified this Plan session — trust these)
- **Test scope is FULL `pytest tests/`**, NOT the 3-dir default — import sites live in `lab/ ad_telegram/
  qa/ scripts/ main.py scheduled_jobs.py` + tests in `tests/{lab,ad_telegram,qa,mock_server}` + root
  `tests/test_*.py`. The default ~15s run will miss broken `lab/` imports.
- **`topic_service` was OMITTED from design §5.** Owner-resolved (this session): → `libs/topics/`
  (Task 3, its own folder). `templates/topic_group.py` STAYS in `templates/` (do not move it).
- **TDD framing for a pure move:** the existing suite IS the test. `git mv` makes it RED
  (ModuleNotFoundError on the old path); rewriting imports makes it GREEN. Do NOT author new assertion
  tests for relocation. Every batch ends on a green FULL suite + `python -Ic "import main"`.
- **Both import forms must be rewritten:** dotted (`libs.X.mod`) AND package (`from libs.X import mod`).
  Grep-enumerated package-form sites: `from libs.common import timezone` ×1 (report_window),
  `from libs.services import …` ×5 (tests), `from libs.mcp import …` ×7, `from libs.excel import …` ×2.
  Zero `from libs import <root-mod>` forms exist.
- **2 genuine drift-locks need a HAND-EDIT, not just an import rewrite:**
  (a) `tests/libs/llm/mcp/test_no_project_import.py` — `parents[3]`→`parents[4]` AND
  `/ "libs" / "mcp"` → `/ "libs" / "llm" / "mcp"` (Task 5 Step 4). Verify it PASSES at the new path.
  (b) mock drain imports: `tests/mock_server/e2e_harness.py:40` (claude_process_manager) +
  `client.py:122` (claude_runner) → `libs.llm.engine.*` (Task 4) — miss them and E2E renders die with
  `ServerDisconnectedError`.
- `test_country_source_drift.py` asserts on `libs.common.phone.SUPPORTED_COUNTRIES` (NOT ad_sources) —
  import-only rewrite, moves to `tests/libs/core/` (Task 1).
- **String-literal targets (≈40) ARE rewritten by the recipe — intended.** `patch("libs.services.
  claude_process_manager.query")`, `monkeypatch.setattr("libs.common.timezone.business_today", …)`,
  `makeLogRecord({"name": "libs.services.claude_process_manager"})` etc. The sed is text-based so it
  rewrites these too (a stale patch string → `ModuleNotFoundError`); `grep==0` catches misses.
- **Logging `module` tag is move-neutral (verified):** `logging_config._module_for` keys on the
  `"claude"` substring → `libs.llm.engine.claude_*` still tags `assistant`; non-claude `libs.*` stay
  untagged. NO `logging_config.py` edit needed (its `libs.*.claude_*` wildcard already covers it).
- **No `test_report_builder.py` exists** — design §7 is wrong on this; nothing to move (Clarify #2).
- **Cycle-safety VERIFIED:** `models/` imports only `models.enums` (leaf) → `core→models` is one-way,
  acyclic; `core/discovery`→`middleware` is TYPE_CHECKING-only. So core/ lands first cleanly.
- **`libs/llm/mcp/__init__.py` KEEPS its re-exports** (package public API, not a compat shim) — 7
  package-form sites rely on it. All OTHER new `__init__.py` are empty. `libs/telegram/__init__.py`
  stays bare (no re-exports — would risk telegram↔templates package-load cycles).
- **CLAUDE.md NOT editable this phase.** `CLAUDE.md:30` cites stale `libs.i18n._t` → the plan PROPOSES
  the edit to the owner (Task 7 / "Suggested improvements"), does not apply it. Only the 4 rule files
  (`timezone.md · templates.md · testing.md · database.md`) are owner-authorized to edit here.
- Standalone bundles (`potential-normalizer/ document-reader/ qa-assistant/ lab-operator/ contacts/`)
  import 0 moved paths — leave untouched.

## NEXT
**Execute** — fresh `/clear`'d main-context session, invoke the `dev-execute` skill, work
`docs/development/plans/2026-06-29-libs-reorg.md` Task 1→7, committing each green task. Then update this
hand-off (tick Execute + commit hash) and commit.

## OUT of scope
Any behaviour change · `apps/` move · repo-root `ai/` brain bundles + `ai/skills/` · `docs/` reorg · `scripts/` reorg · renaming `models/`→`domain/` / `templates/`→`presentation/`.
