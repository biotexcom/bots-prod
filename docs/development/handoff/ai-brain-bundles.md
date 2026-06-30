# Hand-off — ai/ brain bundles (repo restructure phase 4)

**Backlog row:** `docs/development/backlog.md` → §infra → "REPO-ARCH: ai/ brain bundles".
**Design:** `docs/development/plans/2026-06-29-ai-brain-bundles-design.md` — DONE (commit `d015d559`).
**Plan:** — not written yet (NEXT).

## 4-stage checklist
- [x] **Design** — `superpowers:brainstorming` → `docs/development/plans/2026-06-29-ai-brain-bundles-design.md` (commit `d015d559`)
- [ ] **Plan**
- [ ] **Execute**
- [ ] **Post-work**

## WHAT this phase is
4th phase of the repo restructure. Give every LLM **brain** (the prompt + skills driving each `claude -p` / Agent-SDK surface) ONE repo-root home **`ai/`**, sibling to `apps/` + `libs/`, and SIMPLIFY the engine to load brains by path — no build script, no per-bundle `.git`, no generated bundles. **Pure relocation + engine wiring; NO change to brain CONTENT.**
Restructure order: `libs/` reorg → `apps/` move → `docs/`+process-rules → **`ai/` (this)** → Gemini external-review (closing, parked).

## LOCKED decisions (owner-confirmed 2026-06-29) — see design §2
- `ai/` = content only (markdown): `common/` (shared, DRY) · `surfaces/` (user-facing) · `mcp/` (helper brains). NO `brains/` wrapper. Per-surface registry stays CODE in `libs/`.
- Canonical per-surface layout: `CLAUDE.md` + `.claude/rules/*.md`. NO `settings.json` in `ai/` — permissions programmatic.
- Engine reads the folder and injects: `system_prompt` (CLAUDE.md + rules + named common fragments) + `setting_sources=[]`. All 3 setup scripts DELETED.
- **qa is IN this phase.** Skills authored directly in `ai/surfaces/qa-assistant/<proj>/skills/<feature>/SKILL.md` (one folder per project = one local PLUGIN via the SDK `plugins` option, auto-namespaced `<proj>:<feature>`). NO `plugins/` folder in path, NO `specs-index`.
- **CLAUDE.md spec-sync block is KEPT — DO NOT DELETE** (owner DECISION REVERSED 2026-06-29; supersedes the earlier "delete / option B"). The docs-process-rules phase moved SPEC SYNC + ENGLISH SKILLS + ASSISTANT DELIVERY into `CLAUDE.md` `## Spec sync` (deferred to a future `specs.md`); this phase leaves the spec governance in place. CAVEAT: the ASSISTANT DELIVERY block names `setup_qa_assistant.sh` (deleted here) — UPDATE that block's mechanics wording to the `ai/surfaces/qa-assistant/` loader, do NOT delete the spec rules. Drift-lock tests repoint where qa skill files physically move.
- ONE engine class (`ClaudeProcessManager`); only `_build_options` + `SurfaceConfig` change.
- `messaging.md` + `purchase-control.md` → `ai/common/rules/` now (update the 1 backlog citation in MED-TREAT row).

## SCOPE of next step (Plan)
Run the Plan stage via the now-live cycle (`.claude/rules/process.md` route → invoke the `dev-plan` skill):
- Read `CLAUDE.md` + `.claude/rules/process.md` + the design + every relevant global skill IN MAIN CONTEXT (subagents forbidden). Skill checklist per the `dev-plan` skill (likely: python-layered-architecture, python-design-patterns, async-python-patterns, error-handling, testing-strategies, telegram-features SKIP — decide each, with the audit trail).
- `superpowers:writing-plans` → `docs/development/plans/2026-06-29-ai-brain-bundles.md` with TDD steps.
- The plan re-reviews scope ("what did we miss?") and makes its FINAL task: confirm no brain CONTENT changed + suite green.
- Plan covers, in order: create `ai/` tree → `git mv` brains per design §4 → engine `_build_options`/`SurfaceConfig`/`claude_pools.py`/`config.py` (design §5) → delete 3 scripts + Dockerfile RUN lines → re-point `.env.test`/`.gitignore` → UPDATE (not delete) the CLAUDE.md ASSISTANT-DELIVERY block's mechanics wording to the `ai/` loader, KEEP SPEC SYNC + ENGLISH SKILLS → repoint drift-lock tests `tests/libs/docs/*` where qa skill files move → per-surface prompt+tools parity test (design §9/§10).

## READ-FIRST (Plan session)
1. `.claude/rules/process.md` (the dev-cycle route) + the `dev-plan` skill — cycle + skill checklist + audit-trail requirement.
2. `docs/development/plans/2026-06-29-ai-brain-bundles-design.md` — THIS design (scope, move table §4, engine §5, SDK facts §6, CLAUDE.md/tests §7, risks §9, acceptance §10).
3. `CLAUDE.md` `## Spec sync` (KEPT — owner reversal 2026-06-29) — to know exactly what STAYS; only the ASSISTANT-DELIVERY mechanics wording may be updated.
4. Engine code (POST-libs-reorg paths — the design still cites the OLD ones): `libs/llm/engine/claude_process_manager.py` (`_build_options`), `libs/llm/engine/normalizer_surface.py` (`SurfaceConfig`/`SURFACES`), `libs/providers/claude_pools.py` (UNCHANGED), `libs/core/config.py`.
5. Scripts to delete: `scripts/setup_qa_assistant.sh`, `setup_surface.sh`, `setup_potential_normalizer.sh`; `deployment/Dockerfile` RUN lines.
6. Drift-lock tests: `tests/libs/docs/*` (incl. `test_manager_skills_english_only.py`, `SKILL_PROJECTS`).
7. Memory: `project_potential_normalizer_local_setup`, `project_s49_architecture`, `reference_agent_sdk_billing_june15`.

## GOTCHAS
- **New process IS live** — `.claude/rules/process.md` (route) + the `dev-*` skills now govern the cycle (the docs-process-rules phase shipped). Follow process.md's route; invoke `dev-plan` for the Plan stage.
- **Editing CLAUDE.md is normally FORBIDDEN** — allowed here ONLY because this is the owner-authorized restructure, and ONLY to UPDATE the ASSISTANT-DELIVERY block's mechanics wording (design §7). KEEP SPEC SYNC + ENGLISH SKILLS; do NOT delete the spec blocks; do not touch anything else in CLAUDE.md.
- `potential-normalizer/` is GITIGNORED today — after the move it becomes tracked `ai/surfaces/potential-normalizer/`; drop it from `.gitignore`.
- `setting_sources=[]` does NOT block auto-memory / `~/.claude.json` — set `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` in the bot env (design §9).
- Normalizer rule ORDER matters — preserve via `1-…7-` prefix; assert concatenated prompt matches today's order.
- Confirm per-project plugins resolve as `<proj>:<feature>` with a 10-min LAB spike before relying on it (design §6).
- **`libs/` reorg HAS LANDED (2026-06-29).** Engine files are now under `libs/llm/engine/`
  (`claude_process_manager.py`, `normalizer_surface.py`); config is `libs/core/config.py`;
  `libs/providers/claude_pools.py` is unchanged. The design doc (§5/§7 READ-FIRST) still cites
  the OLD paths (`libs/services/…`, `libs/config.py`) — re-point them in Plan. NOTE: this phase
  runs BEFORE `apps/` move (owner reordered 2026-06-30: ai before apps), so feature projects are
  still at top-level (`qa.*`, not `apps.qa.*`).
- Spec blocks are KEPT (owner reversal 2026-06-29) — the spec-pair + English-skills PROSE stays in `CLAUDE.md` `## Spec sync`; do NOT delete it. Only the ASSISTANT-DELIVERY mechanics wording (names `setup_qa_assistant.sh`, deleted here) gets updated to the `ai/` loader so it doesn't go stale. Full re-homing = future `specs.md` docs pass.

## NEXT
**Plan** — read context in main context (skill audit trail) → `superpowers:writing-plans` → `docs/development/plans/2026-06-29-ai-brain-bundles.md` (TDD steps) → owner review → tick Plan here (+ commit hash) + refresh this hand-off for Execute.

## OUT of scope
`docs/` inversion to `development/` + `system/<proj>/` · re-homing the (KEPT, not deleted) spec guidance into `dev-*` + a path-map rule (future `specs.md`) · the `others/` catch-all · `doctor-operator` (moves with MED-DOC) · SELFOPT · any brain CONTENT / report / MCP-tool change · Gemini external-review.
