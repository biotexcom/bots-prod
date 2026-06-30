# Hand-off — ai/ brain bundles (repo restructure phase 4)

**Backlog row:** `docs/development/backlog.md` → §infra → "REPO-ARCH: ai/ brain bundles".
**Design:** `docs/development/plans/2026-06-29-ai-brain-bundles-design.md` — DONE (commit `d015d559`).
**Plan:** `docs/development/plans/2026-06-29-ai-brain-bundles.md` — DONE (commit `3ec7932e`).

## 4-stage checklist
- [x] **Design** — `superpowers:brainstorming` → `docs/development/plans/2026-06-29-ai-brain-bundles-design.md` (commit `d015d559`)
- [x] **Plan** — `superpowers:writing-plans` → `docs/development/plans/2026-06-29-ai-brain-bundles.md` (commit `3ec7932e`)
- [x] **Execute** — TDD T0→T9, commits `4b4fd16e`..`8d085694` (10 task commits; final `8d085694`)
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
- **qa delivery collision RESOLVED — owner Variant 1 (2026-06-30):** the qa brain
  `assistant-claude.md` hard-codes "open `specs-index` first" + hyphen skill names; the design
  deletes specs-index + renamespaces to per-project plugins (`<proj>:<feature>`), which breaks
  the brain. Owner SANCTIONED a MINIMAL edit to ONLY the `## Knowledge = Skills` routing block
  (drop specs-index step, plugin-namespace examples) — treat as delivery wiring, not a knowledge
  change. Rest of the brain untouched. See memory `project-ai-brain-bundles-qa-brain-edit`.
- **docs/<proj>/*.md (31 manager specs) STAY canonical** in `docs/`; `ai/` gets COMMITTED
  verbatim copies (not git mv) under `ai/surfaces/qa-assistant/<proj>/skills/<feature>/SKILL.md`,
  drift-locked byte-equal. Only the qa BRAIN (`assistant-claude.md`) git-mv's to `ai/`.

## Task 0 spike findings (recorded at Execute 2026-06-30, live LAB CLI 2.1.196, SDK 0.2.95)
Ran two throwaway live-CLI probes on LAB (prod now on a SEPARATE Claude account — owner
confirmed 2026-06-30, shared-OAuth risk gone). Results:
- **Skill-name pattern:** reference string is **`<plugin-dir-name>:<skill-folder-name>`**, and
  the **skill FOLDER name drives the suffix — NOT the frontmatter `name:`**. Probe: plugin root
  dir `call`, skill folder `aaa-folder` with frontmatter `name: bbb-name` → the CLI listed it as
  slash-command `call:aaa-folder` and the model invoked `Skill(skill="call:aaa-folder")`
  successfully (folder≠name loads fine; the CLI does NOT require folder==name). With T6's folder
  convention `<proj>-<stem>` under plugin root `<proj>`, the reference is **`<proj>:<proj>-<stem>`**
  → e.g. `call:call-disposition`, `potential:potential-track-b`. The plan's default guess is
  CONFIRMED. (Frontmatter `name:` stays byte-locked to `<proj>-<stem>` from the docs copies; it
  is irrelevant to the reference string — only the folder matters.)
- **Prompt mode:** **`replace` (bare `str`) — CONFIRMED, use it.** With
  `system_prompt="<brain>"` + `setting_sources=[]`: (qa) the `Skill` tool was present, fired, and
  routed correctly (skill returned its secret PINEAPPLE-42); (document-reader) with
  `tools=preset/claude_code` + `Read` allowed, the `Read` tool fired and read a file verbatim
  (ZEBRA-77). No degradation → NO need for preset+append. Pin `system_prompt_mode="replace"`.
- **Rule order:** **design `1-7` order — accept it.** Today's order is not observably dumpable
  (the live bundle loads rules via the CLI's default setting-sources from `cwd`); the new engine
  reads `sorted(.claude/rules/*.md)`, so the `1-formatting … 7-treatment` numeric prefixes give a
  deterministic formatting→glossary→examples→actions→reason-quality→pipeline-knowledge→treatment
  order — exactly the setup-script's `cp` authoring order. Use `1-7` (plan/design decision).

## SCOPE of next step (Execute)
Run Execute via `.claude/rules/process.md` → invoke `dev-execute` and follow the plan
`docs/development/plans/2026-06-29-ai-brain-bundles.md` task-by-task (TDD; commit each green
task; subagents forbidden for the work; **do NOT deploy**). 10 tasks: T0 LAB spike → T1 engine
brain-injection (dual-mode) → T2 SurfaceConfig → T3 config ai/ paths → T4 relocate
potential-normalizer → T5 relocate lab-operator+document-reader+common → T6 relocate qa
(+sanctioned brain edit) → T7 Docker/ignore/env → T8 CLAUDE.md wording → T9 final
verification (`/prove-pure-move` + full suite). Per-surface provider brain-flip co-locates with
each file move (never point a provider at a missing brain).

## READ-FIRST (Execute session)
1. `docs/development/plans/2026-06-29-ai-brain-bundles.md` — THE plan (zero-context TDD steps,
   Clarify Log Q1-Q8, file map, coverage map). Read it in full first.
2. `docs/development/plans/2026-06-29-ai-brain-bundles-design.md` — the design (move table §4,
   engine §5). NOTE: the design's §5 paths are PRE-libs-reorg; the plan already re-points them.
3. `CLAUDE.md` `## Spec sync` — KEEP intact; only T8 touches the ASSISTANT-DELIVERY wording.
4. Engine: `libs/llm/engine/claude_process_manager.py`, `libs/llm/engine/normalizer_surface.py`;
   providers `potential/providers/normalizer.py`, `qa/providers/qa_provider.py`,
   `libs/providers/claude_pools.py`, `lab/providers/intake.py`; `libs/core/config.py`.
5. Memory: `project-ai-brain-bundles-qa-brain-edit` (the Variant-1 ruling).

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

## GOTCHAS discovered at Plan (in addition to those above)
- **Engine reality ≠ design §5 sketch.** Today `_build_options` passes `cwd` + NO
  `system_prompt`/`setting_sources` → the CLI loads the brain from `cwd` via its DEFAULT
  setting-sources (`["user","project"]`), bounded by the bundle's own `.git`. Verified by
  READING the installed `claude_agent_sdk` 0.2.95 source (`_internal/transport/
  subprocess_cli.py`), not the docs. The switch to `system_prompt`+`setting_sources=[]` is a
  REAL engine change; the plan uses a dual-mode (`brain_dir=None` = legacy) so it lands
  incrementally green.
- **FOUR managers, not one.** potential-normalizer = `NormalizerProcessManager` +
  `TreatmentNormalizerProcessManager` (both); qa = direct `ClaudeProcessManager`; doc-reader +
  lab-operator via `SurfaceConfig`. All four constructed in DIFFERENT providers → the
  brain-source params go on the MANAGER constructor (sink), threaded through `SurfaceConfig`
  for the two config-driven surfaces.
- **Design UNDERCOUNTED test repoints.** Moving brains out of `docs/` ALSO breaks
  `test_docs_system_structure.py` (normalizer + assistant-claude asserts) and
  `test_no_trainee_in_skill_sources.py` (assistant path); `test_dockerignore_skill_projects.py`
  parses `SKILL_PROJECTS` from the deleted script. Plan T4/T5/T6/T7 handle all.
- **`.dockerignore` `*.md` is ROOT-ONLY** (Docker `*` doesn't cross `/`) → `ai/` ships by
  default; NO `!ai` needed (the dockerignore edits are pure cleanup).
- **`BASE_DIR` latent quirk (NOT fixed here).** `libs/core/config.py::BASE_DIR` resolves to
  `libs/` post-reorg, so `env_file=BASE_DIR/.env` points at a non-existent `libs/.env`;
  prod/tests work only via `os.environ`/conftest pre-load. The plan uses `REPO_ROOT =
  parents[2]` for ai/ paths. FLAG to owner — out of scope to fix.
- **Permissions = `disallowed_tools`.** Each deleted `settings.json` deny list → programmatic
  `disallowed_tools`: doc-reader `Edit,Write,Bash,NotebookEdit` (Read ALLOWED — vision); the
  other three add `Read`.
- **Deploy-time (owner, when this ships):** the prod `.env` `*_PROJECT_PATH` vars (if still
  set) would OVERRIDE the new in-repo ai/ defaults and point at the now-deleted bundles → fail
  loud. Owner must CLEAR/repoint them at deploy. Also `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` is
  added to the Dockerfile; stale root bundle dirs (`qa-assistant/` etc.) on LAB/prod are
  harmless leftovers to delete.
- **Open owner proposals (from Plan):** (1) fix `BASE_DIR` post-reorg; (2) design sign-off
  checklist could include "grep tests for every moved path". Both in the plan's "Suggested
  skill/rule improvements".

## EXECUTE RESULTS (2026-06-30) — what shipped + what to know for Post-work

**All 10 tasks done; full `pytest tests/` = 5338 passed, 1 xfailed, 3 pre-existing failures
(see below). `/lint` (ruff + mypy --strict) clean on every changed file.** Commits
`4b4fd16e`..`8d085694` on `master`. NOT deployed.

**Brains relocated + engine wired (verified):**
- Engine `_read_brain` + brain-injection branch in `claude_process_manager.py`
  (`system_prompt` + `setting_sources=[]` + `plugins` + `disallowed_tools`); `brain_dir=None`
  keeps legacy behaviour byte-identical.
- All 4 surfaces flipped to brain injection (potential-normalizer ×2 managers, document-reader,
  lab-operator, qa). Config defaults the 4 paths into `ai/` via `REPO_ROOT`.
- `ai/` tree (12 brain files + 31 qa skill copies) ships in the Docker image — **verified by a
  real `docker build`** (image built clean, `ai/**` present, `scripts/` excluded). Auto-memory
  disabled via `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`.
- **Pure-move proof:** all 12 moved brain markdown files are byte-IDENTICAL base→HEAD; the qa
  brain shows ONLY the sanctioned routing-block delta; the 31 skill copies are equality-locked to
  `docs/`. No brain CONTENT changed beyond the owner-sanctioned routing block.

**Plan UNDERCOUNTED test repoints (Q8 missed 7; all fixed, plan amended in-place):**
1. `tests/potential/flows/test_advisor_wiring_drift.py` — `_RULES_TABLE` → `ai/.../4-actions.md`.
2. `tests/potential/test_normalizer_prompt_no_confirm_line.py` — read the STALE built bundle
   (false-green); repointed to `ai/.../1-formatting.md` + `3-examples.md`.
3-4. `tests/lab/test_vision_bank.py` + `test_video_vision_bank.py` — `bundle_dir`→`brain_dir` +
   mirror new provider wiring (opt-in `@pytest.mark.vision`, excluded by default).
5. `tests/libs/providers/test_claude_pools.py` — fixture now points at a real tmp brain dir
   (provider reads brain at construction).
6-7. `tests/qa/test_assistant_brain.py` + `test_assistant_brain_drift.py` — brain path → `ai/`.
   Plus `tests/qa/providers/test_qa_provider_model.py` (real settings, not MagicMock) and a
   freshened `specs-index` comment in `test_qa_process_manager.py`.
   `tests/libs/docs/test_dockerignore_skill_projects.py` was REWRITTEN (it parsed the deleted
   script) — pulled into T6 to keep tasks green.

**Plan REORDERS (amended in-place, all noted in the plan file):**
- `.gitignore` 4-bundle-line removal PULLED EARLIER (commit `2eb2a64a`, before T6) — the
  `qa-assistant/` ignore would have blocked `git add` of the 31 new skill copies.
- dockerignore-lock rewrite folded into T6 (deleting the qa script breaks it); T7 Step 4 = no-op.

## POST-WORK NOTES / GOTCHAS
- **3 PRE-EXISTING failures, NOT this phase:** `tests/qa/scenarios/test_owner_report_e2e.py`
  (happy_path / empty_window / build_failure) fail with «У вас нет доступа» (owner-access seeding,
  pre-Claude). PROVEN pre-existing by stashing all phase work and re-running on the clean tree.
  Matches memory `project-lab2b-postwork` ("3 pre-existing qa owner_report fails unrelated").
  Do NOT attribute them to this phase.
- **`.env.test` is GITIGNORED** — its two `*_PROJECT_PATH` overrides were removed LOCALLY (so the
  in-repo `ai/` defaults apply) but the file is not tracked, so that edit is local-only. Tests
  pass because the defaults now resolve in-repo.
- **4 stale root bundle dirs** (`./qa-assistant/`, `./potential-normalizer/`, `./document-reader/`,
  `./lab-operator/`) are now UNTRACKED (gitignore patterns removed) and show in `git status`.
  They each contain an embedded `.git` (so git won't recurse-commit them). They are dead build
  output — safe to `rm -rf` on LAB/dev; left in place per the plan. Do NOT commit them.
- **`.claude/commands/harden-skill.md`** is an untracked stray from a PRIOR session (owner-governed
  zone) — leave untracked, do NOT commit (it is NOT part of this phase).
- **T0 spike** consumed a few live-CLI calls on LAB (prod confirmed on a SEPARATE Claude account
  2026-06-30 → no shared-OAuth risk). Findings recorded above.
- **Deploy-time (owner, when this ships)** — unchanged from the plan's "Deploy notes": clear/repoint
  the prod `.env` `*_PROJECT_PATH` vars, confirm `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` in the
  container, delete the stale root bundle dirs on LAB/prod.

## NEXT
**Post-work** — invoke `dev-post-work`; run the strict quality gate (`/lint` → `/test-quality` →
`/audit` etc. per the skill) over the phase diff (base `053f3170`), fix findings, then close the
phase (delete plan + hand-off + backlog row per `dev-post-work`). Full suite already green bar the
3 pre-existing owner_report failures. NO deploy (owner ask required).

## OUT of scope
`docs/` inversion to `development/` + `system/<proj>/` · re-homing the (KEPT, not deleted) spec guidance into `dev-*` + a path-map rule (future `specs.md`) · the `others/` catch-all · `doctor-operator` (moves with MED-DOC) · SELFOPT · any brain CONTENT / report / MCP-tool change · Gemini external-review.
