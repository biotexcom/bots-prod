# Hand-off — libs/ reorganization (layout A)

**Backlog row:** `docs/development/backlog.md` → §infra → "REPO-ARCH: libs/ reorg".
**Design:** `docs/development/plans/2026-06-29-libs-reorg-design.md` (READ FIRST — complete spec).
**Plan:** — (not written yet).

## 4-stage checklist
- [x] **Design** — `docs/development/plans/2026-06-29-libs-reorg-design.md` · commit `411c3fe1`
- [ ] **Plan** — `superpowers:writing-plans` → `docs/development/plans/2026-06-29-libs-reorg.md`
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

## SCOPE of next step (Plan)
Write TDD step-plan `docs/development/plans/2026-06-29-libs-reorg.md`:
- Order batches so **`core/` lands first** (others depend on it; avoids import cycles).
- One batch per old-path group (core, telegram, llm/engine, llm/mcp, reporting), each: move modules → rewrite imports → mirror-move tests → green suite.
- Final batch: edit the 4 rule files + delete empty `common/ services/ excel/` + grep==0 assertion.
- Plan MUST carry the skill audit trail (read/skip per skill) per the `dev-plan` skill.

## READ-FIRST (Plan session)
1. `docs/development/plans/2026-06-29-libs-reorg-design.md` — full move table (§5), churn numbers (§6), test-mirror (§7), rule edits (§8), acceptance (§10).
2. `.claude/rules/process.md` (the dev-cycle route) + the `dev-plan` skill — cycle + skill checklist + audit-trail requirement (read in full).
3. `CLAUDE.md` — monorepo/layering rules.
4. Skills to weigh: `python-layered-architecture` (placement + import direction — RELEVANT), `python-idioms`, `python-testing-strategies` (test mirror). Most others likely SKIP (no behaviour change) — prove each in the audit trail.

## GOTCHAS
- **229 files** import `libs.i18n` — biggest single rewrite.
- **`timezone.md` hardcodes** `libs/common/timezone.py` as "the ONE clock module" → MUST edit to `libs/core/timezone.py` in this phase.
- 4 rule files cite old paths: `timezone.md · templates.md · testing.md · database.md` (editing rules is owner-authorized for THIS phase). Exact lines via grep at Plan.
- Dissolving `common/` may expose import cycles → land `core/` first; `core/` imports nothing else in `libs/`.
- Tests mirror source → ~85 test files rewritten; re-point genuine drift-locks (`test_no_project_import.py`, `test_country_source_drift.py`, `mock_server/client.py`+`e2e_harness.py` drain lists, content-filter + behaviour-capture locks).

## NEXT
**Plan** — read the design + `.claude/rules/process.md` in main context (no subagents), then invoke the `dev-plan` skill (`superpowers:writing-plans`) → `docs/development/plans/2026-06-29-libs-reorg.md` with TDD batches + skill audit trail. Then update this hand-off (tick Plan + commit hash) and commit.

## OUT of scope
Any behaviour change · `apps/` move · repo-root `ai/` brain bundles + `ai/skills/` · `docs/` reorg · `scripts/` reorg · renaming `models/`→`domain/` / `templates/`→`presentation/`.
