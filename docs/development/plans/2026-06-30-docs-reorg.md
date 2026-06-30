# docs-reorg — Implementation Plan

> **For the executor:** implement task-by-task via `dev-execute` (inline TDD, subagents
> FORBIDDEN — house rule). Steps use `- [ ]` for tracking. Run the suite after every task;
> each task ends GREEN + a checkpoint commit.

**Goal:** Collapse `docs/` to two buckets — `docs/development/` (untouched) + `docs/system/{apps/<proj>, libs/<code-mirror>}` — delete the 31 duplicate flat manager specs (single home is `ai/`), fold `scripts/` away, trim ignore files, CREATE three authoring skills, WIRE them into the cycle, and DELETE the heavy `## Spec sync` prose from `CLAUDE.md`. Pure docs/tooling move; the assistant runtime reads `ai/`, never `docs/`, so ZERO behaviour change.

**Architecture:** A relocation phase. All technical specs move under `docs/system/` (apps = conceptual grouping of every project's doc-tree; libs = literal mirror of the `libs/` code tree). The 31 manager specs already exist byte-identical under `ai/surfaces/qa-assistant/**/SKILL.md` (verified) and become the SOLE canonical copy. The drift-lock test suite is retargeted from `docs/<proj>/` to `ai/`, the structure lock is rewritten to the new tree, and the `ai == docs` byte-identity lock is removed. Internal cross-links inside every relocated file are repointed (owner directive 2026-06-30); a grep gate proves none dangle.

**Tech Stack:** Markdown docs; Python drift-lock tests (`tests/libs/docs/*` — stdlib `pathlib` + `re`, synchronous, no async/fixtures); `.claude/skills/*` + `.claude/rules/*` markdown (owner-authorised restructure edit); `git mv` for history-preserving moves.

## Global Constraints
- **Owner-authorised restructure** — this phase MAY edit `CLAUDE.md`, `.claude/rules/process.md`, `.claude/rules/dev-setup.md`, `.claude/skills/dev-*`, and CREATE `.claude/skills/{dev-system-spec,dev-manager-skill,dev-ai-brain}/`. Stay strictly within the §3/§4 change-list of the design. Do NOT touch any other rule/skill — **explicitly NOT `webapp/.claude/rules/webapp-dev-plan.md`** (owner: separate concern, leave untouched, not even a proposal).
- **Zero behaviour change** — no production logic edits. The only production `.py` edits are COMMENT-only path repoints (6 files). The runtime reads `ai/`, never `docs/` (verified: no build/setup script reads `docs/`).
- **Suite green after every task** — default scope `pytest tests/call_bot tests/libs tests/potential`; run FULL `pytest tests/` at the moves/deletes and at the end (cross-cutting). The drift-lock target is `tests/libs/docs/`.
- **Floors, never green-on-empty (R3)** — every retargeted glob lock keeps a floor assertion (its dir exists AND is non-empty) so a wrong-path glob fails loud instead of passing over zero files.
- **Stale-ref gate (owner directive)** — after the moves+repoint, the gate `grep -rnE 'docs/(ad_telegram|call|lab|potential|qa|webapp|visa)/|docs/libs/|docs/logging-events\.md' docs/system/` MUST return no matches (exit 1). The new paths contain `docs/system/apps/<proj>/` (substring `apps/<proj>/`, not `docs/<proj>/`) so they never match the gate.
- **Markdown style (CLAUDE.md)** — no blank lines between bullets; one blank line before tables/headings only.
- **Fence un-escape (skills)** — the 3 skill bodies in the design §4.5.1–4.5.3 embed their inner House-structure fence as `\`​`` (backslash + triple-backtick). When creating each real `SKILL.md`, replace every `\`​`` with a plain triple-backtick and verify it renders.

---

## Context briefing

**Read FIRST (in this order):**
1. `docs/development/plans/2026-06-30-docs-reorg-design.md` — the LOCKED design. §3 change-list, §4.1 tree, §4.2 scripts, §4.3 dev-setup text, §4.4 ignore, §4.5.1–4.5.3 the three skill bodies (verbatim), §4.6 wiring, §5 Grill.
2. `.claude/rules/process.md` + this plan.
3. The 7 files in `tests/libs/docs/` — understand each before editing.
4. A sample `ai/surfaces/qa-assistant/call/skills/call-access/SKILL.md` — the retarget target shape (frontmatter `name:` == folder name; STRICT-RULE banner present).

**Verified facts (do not re-derive):**
- All 31 flat manager specs are **byte-identical** to their `ai/.../SKILL.md` copies (checked with `diff`). ⇒ retargeting the content locks to `ai/` scans identical bytes ⇒ they stay green.
- Every `ai/.../skills/<dir>/SKILL.md` has frontmatter `name:` equal to its folder name (`<proj>-<stem>`) and carries the `!! STRICT RULE !!` banner.
- No `.sh`/build/setup script reads `docs/`. The ONLY functional reference to a moved doc is `tests/lab/test_logging_events.py:19` (`Path("docs/lab/system/logging-events.md")`).
- 31 flat manager specs: `ad_telegram/ad-intake`; `call/{access,add-contact,batch-list,calling,disposition,obzvon-guide,phones,refresh,tabs,telephony}` (10); `lab/{general-board,intake}`; `potential/{list,list-filters-search,list-sorting,llm-normalization,main-card,main-card-buttons,main-card-subcards,pipeline-guide,terminal,track-a,track-b,track-c,track-d,transfer}` (14); `qa/{assistant,report}`; `webapp/{add-contact,edit-form}`.

### §2 Skill audit trail (read / skip + proof)
**READ (apply to this phase):**
- `dev-plan` (this stage's checklist) — followed end-to-end.
- `python-testing-strategies` — for the drift-lock rewrites: AAA, one-concept-per-test, parametrize, explicit floor assertions. (Most of its async/fixture guidance is N/A — our locks are synchronous stdlib `pathlib`+`re`; applied the structural-test parts.)
- `python-idioms` — consulted for the test code (`pathlib.Path`, `glob`, set/dict comprehensions, `re`); the rewrites MIRROR the idiomatic patterns already in these files; no new idiom-heavy code is introduced.
- Design doc (§1–§7), `process.md`, all 7 `tests/libs/docs/*`, the 4 cycle skills (`dev-design`/`dev-plan`/`dev-execute`/`dev-post-work`), `dev-setup.md`, `scripts/dev_local_bot_api.md`, `CLAUDE.md` §40–57.

**SKIP (proof of irrelevance):**
- `error-handling-patterns` — no production code path, no `try/except` added; markdown moves + glob asserts have zero exception handling.
- `structured-logging` — zero production `.py` changed; runtime untouched; no log events added/changed.
- `python-layered-architecture` / `python-design-patterns` — no new modules / classes / abstractions / layer placement.
- `async-python-patterns` — no async code.
- `telegram-features` / `fastapi-patterns` / `postgres-patterns` / `redis-patterns` — no handlers / routes / SQL / Redis.
- `test-quality` — its "when NOT" excludes thin structural asserts; our locks are glob/path structural checks, not complex business logic.
- `python-performance` — no hot path.
- `docker-patterns` / `docker-networking-images` — only compose *comments* change; no topology/image/compose-logic change.
- `context7` — no external library API used (stdlib `pathlib`/`re` only).
- `pre-mortem` — Design already ran Grill (§5, ≥5 causes + inversion); Plan re-reviews completeness (below), does not re-grill.
- `tighten-types` / `try-except` — Execute-time audit skills (run at `dev-execute §6` on the changed code), not plan-reading.

### Out of scope
The `apps/` code move + `deployment/{prod,dev}` split · `libs/` internals reorg · `ai/` brain internals · automating the deploy migration · `webapp/.claude/rules/webapp-dev-plan.md` (owner: untouched) · historical design docs in `docs/development/plans/*` (frozen records; not rewritten) · the pre-existing dead refs R6 (`docs/potential/{archive,callback,final}-flow.md` in `archive_confirm.py`/`callback_confirm.py`/`finale.py`/`archive_service.py`/`test_compute_finale_preconditions.py` — already broken before this phase; optional, not blocking).

## Norms & Safeguards
- **TDD direction for relocations:** rewrite the lock to the NEW layout FIRST (RED — files not moved), then move (GREEN). For retargets of always-green content locks, treat as a refactor: edit → suite green → commit, plus a grep proving the lock's root is now `ai/`.
- **Retarget, never just delete (R4):** the 4 manager-skill content locks (`flat_clean`, `english_only`, `one_string_one_table`, `no_trainee`) are RETARGETED to `ai/.../SKILL.md` in the SAME phase the `ai==docs` mirror lock is removed — else the ai skills lose every guard. Retarget BEFORE deleting the flat specs (Task 1 before Task 5) so the floors never see an empty tree.
- **Citation repoint (§4.6e):** the only references to the removed `CLAUDE.md § ENGLISH SKILLS / § SPEC SYNC` are docstrings/assert-messages in `test_manager_skills_english_only.py` + `test_manager_skills_one_string_one_table.py`. Repoint each to `dev-manager-skill` when retargeting those files (Task 1).
- **Frontmatter name rule (retargeted `flat_clean`):** the ai file is always `SKILL.md`, so `name:` must equal the SKILL's PARENT FOLDER name (`<proj>-<stem>`), not the file stem. Assert `name == skill.parent.name` and `name.startswith(f"{proj}-")`.
- **Two project tuples preserved (`flat_clean`):** keep the exact split — content scan over `_PROJECTS = ("potential","call","ad_telegram","qa","webapp")` (lab excluded, as today); floor + frontmatter + 500-line over `_SKILL_PROJECTS = (...,"lab")`. Do NOT change coverage; only the path root changes.
- **Moves use `git mv`** (history-preserving); `mkdir -p` the target tree first.
- **`/prove-pure-move` at Execute §6:** this phase EDITS the moved markdown (cross-links), so it is NOT a pure move — run `/prove-pure-move <pre-phase commit> md` and confirm every diff is an intended path-string repoint; the 6 production `.py` comment edits show as comment-line changes (intended).

## Clarify log (all resolved — nothing open)
- **Cross-link / stale-ref scope** → owner 2026-06-30: FIX the broken links inside every relocated file (Variant 2). Repoint system→system, libs→libs-mirror, manager-twin→`ai/` skill, root `logging-events`→libs mirror. EXCLUDE `webapp/.claude/rules/webapp-dev-plan.md` entirely (separate concern). Active `lab3` hand-off (in the cycle's own pre-authorised `docs/development/`) → repointed (Task 9).
- **`webapp-dev-plan.md`** → owner: do not touch, do not propose.
- **`scripts/migrate_to_local_bot_api.md`** → STAYS (temporary deploy runbook; owner deletes post-migration). Its compose-comment refs (`compose.yaml:117,203`) and `intake.md:244,311` stay. Add the in-file uid-1001-bake note (§4.2).
- **`.dockerignore`** → no change (design §4.4; `scripts` block retained, `docs` ignored, `ai` ships).

## Path mapping reference (used by Tasks 4 & internal repoint)

**System spec moves** — `git mv docs/<proj>/system/<...> docs/system/apps/<proj>/<...>` for `proj ∈ {ad_telegram, call, lab, potential, qa, webapp}` (the `normalizer/` subdirs move with their parent: `docs/<proj>/system/normalizer/X.md → docs/system/apps/<proj>/normalizer/X.md`).

**Visa** (all-technical; flat + system both land in `docs/system/apps/visa/`, the `system/` level FLATTENS):
- `docs/visa/system/{alerts,post-birth,stay-history}.md → docs/system/apps/visa/{...}.md`
- `docs/visa/{architecture,database,rules}.md → docs/system/apps/visa/{...}.md`
- `docs/visa/actions/*.md → docs/system/apps/visa/actions/*.md`
- `docs/visa/girls/*.md → docs/system/apps/visa/girls/*.md`
- `docs/visa/menu/menu.md → docs/system/apps/visa/menu/menu.md`

**Libs mirror moves** (`docs/system/libs/<mirror>`):
| Old | New |
|---|---|
| `docs/libs/claude/pool.md` | `docs/system/libs/llm/engine/pool.md` |
| `docs/libs/claude/surfaces.md` | `docs/system/libs/llm/engine/surfaces.md` |
| `docs/libs/mcp/surface-gate.md` | `docs/system/libs/llm/mcp/surface-gate.md` |
| `docs/libs/vision/read-file-service.md` | `docs/system/libs/llm/mcp/tools/read-file-service.md` |
| `docs/libs/topics/group-guard.md` | `docs/system/libs/middleware/feature/group-guard.md` |
| `docs/libs/topics/topic-service.md` | `docs/system/libs/topics/topic-service.md` |
| `docs/libs/access/laboratory-role.md` | `docs/system/libs/models/laboratory-role.md` |
| `docs/logging-events.md` (root) | `docs/system/libs/middleware/dispatcher/logging-events.md` |

**Internal cross-link repoint rules** (apply to all files now under `docs/system/`, in THIS order):
1. Special brain refs first (they sit under a `/system/` or `/libs/` path that would otherwise mis-map):
   - `docs/qa/system/assistant-claude.md → ai/surfaces/qa-assistant/CLAUDE.md`
   - `docs/libs/vision/document-reader.md → ai/mcp/document-reader/CLAUDE.md`
2. `docs/<proj>/system/ → docs/system/apps/<proj>/` for the 6 projects (covers system→system + `normalizer/` subpaths).
3. `docs/visa/system/ → docs/system/apps/visa/` THEN `docs/visa/ → docs/system/apps/visa/` (order matters — system-prefix first).
4. The 7 explicit libs paths + root `docs/logging-events.md` → their mirror targets (table above). Run AFTER rule 2 so only the root `docs/logging-events.md` literal remains.
5. Manager-twin refs `docs/<proj>/<stem>.md` (no `/system/`, `stem` ∈ that project's manager-stem list) → `ai/surfaces/qa-assistant/<proj>/skills/<proj>-<stem>/SKILL.md`. Run LAST (after rule 2 consumed all `/system/` paths). Manager-stem lists = the 31 specs grouped by project (Context briefing).
- Bare-dir prose refs (`docs/potential` with no trailing file, e.g. "the docs/potential card") are left as-is — prose, not a file link, not caught by the gate.
- **GATE:** iterate rules 1–5 until `grep -rnE 'docs/(ad_telegram|call|lab|potential|qa|webapp|visa)/|docs/libs/|docs/logging-events\.md' docs/system/` returns nothing.

---

## Task 1: Retarget the 4 manager-skill content locks to `ai/`

**Files:**
- Modify: `tests/libs/docs/test_docs_flat_clean.py`
- Modify: `tests/libs/docs/test_manager_skills_english_only.py`
- Modify: `tests/libs/docs/test_manager_skills_one_string_one_table.py`
- Modify: `tests/libs/docs/test_no_trainee_in_skill_sources.py`

**Interfaces:**
- Consumes: the `ai/surfaces/qa-assistant/<proj>/skills/*/SKILL.md` tree (already present, byte-identical to flat specs).
- Produces: 4 content locks now scanning `ai/.../SKILL.md` instead of `docs/<proj>/*.md`, with floors intact and CLAUDE-§ citations repointed to `dev-manager-skill`.

- [ ] **Step 1: Record baseline green.** Run `pytest tests/libs/docs -q`. Expected: PASS (current state, locks on `docs/`).

- [ ] **Step 2: Retarget `test_manager_skills_english_only.py`.** Replace the docs root + glob with the ai root; keep the Cyrillic logic and parametrization identical. Change:
  - `_DOCS_DIR = Path(__file__).resolve().parents[3] / "docs"` → `_QA = Path(__file__).resolve().parents[3] / "ai" / "surfaces" / "qa-assistant"`
  - in `test_manager_skills_have_no_russian_outside_ru_uz_tables`: `skills_dir = _DOCS_DIR / project; skills = sorted(skills_dir.glob("*.md"))` → `skills = sorted((_QA / project / "skills").glob("*/SKILL.md"))`; keep `assert skills, f"no skill files found for {project}"` (floor).
  - Module docstring + the assert-message tail: replace `docs/<project>/*.md` → `ai/surfaces/qa-assistant/<project>/skills/*/SKILL.md` and `CLAUDE.md § ENGLISH SKILLS + RU/UZ STRINGS TABLE` → `dev-manager-skill`.
  - Keep `SKILL_PROJECTS` exported (imported by the one-string test).

- [ ] **Step 3: Retarget `test_manager_skills_one_string_one_table.py`.** Same root swap:
  - `_DOCS_DIR = ... / "docs"` → `_QA = ... / "ai" / "surfaces" / "qa-assistant"`.
  - `_skills(project)`: `sorted((_QA / project / "skills").glob("*/SKILL.md"))`; keep the `assert skills` floor.
  - Repoint the two assert-message citations `CLAUDE.md § SPEC SYNC` / `CLAUDE.md § ENGLISH SKILLS` → `dev-manager-skill`. Keep the `from tests.libs.docs.test_manager_skills_english_only import SKILL_PROJECTS` import (filename unchanged).

- [ ] **Step 4: Retarget `test_no_trainee_in_skill_sources.py`.** Replace `_flat_specs()`:
  ```python
  _QA = _ROOT / "ai" / "surfaces" / "qa-assistant"

  def _skill_sources() -> list[Path]:
      paths: list[Path] = []
      for proj in _SKILL_PROJECTS:
          paths.extend(sorted((_QA / proj / "skills").glob("*/SKILL.md")))
      assert paths, "no SKILL.md sources found — retarget glob is wrong"  # floor (R3)
      paths.append(_ROOT / "ai" / "surfaces" / "qa-assistant" / "CLAUDE.md")
      return paths
  ```
  Update `test_no_trainee_word_in_skill_sources` to call `_skill_sources()`. Update the docstring: "no 'trainee'/'тренер' in any manager SKILL source (`ai/.../SKILL.md`) or the assistant brain".

- [ ] **Step 5: Retarget `test_docs_flat_clean.py`.** Swap the scan root to `ai/`, preserve BOTH project tuples and the frontmatter-name rule change:
  - `_DOCS = _ROOT / "docs"` → `_QA = _ROOT / "ai" / "surfaces" / "qa-assistant"`. Keep `_PROJECTS = ("potential","call","ad_telegram","qa","webapp")` and `_SKILL_PROJECTS = ("call","potential","qa","webapp","ad_telegram","lab")`.
  - `_flat_md_files()` → iterate ai skills for `_PROJECTS`:
    ```python
    def _skill_md_files() -> Iterator[Path]:
        for proj in _PROJECTS:
            d = _QA / proj / "skills"
            if not d.is_dir():
                continue
            yield from sorted(d.glob("*/SKILL.md"))
    ```
  - `test_skill_projects_ship_flat_specs` floor → assert each `_SKILL_PROJECTS` has ai skills: `d = _QA / proj / "skills"; assert d.is_dir(); assert list(d.glob("*/SKILL.md")), f"{proj} ships no skills"`.
  - `test_skill_specs_under_500_lines` → iterate `(_QA / proj / "skills").glob("*/SKILL.md")` for `_SKILL_PROJECTS`.
  - `test_flat_specs_have_skill_frontmatter` → iterate ai skills; the name check becomes:
    ```python
    expected = f.parent.name  # folder == <proj>-<stem>
    assert name.group(1) == expected, f"{f}: name must be '{expected}', got '{name.group(1)}'"
    assert expected.startswith(f"{proj}-"), f"{f}: folder must start '{proj}-'"
    ```
  - Update the module docstring + the stale `setup_qa_assistant.sh` comment: drop the dead-script mention; keep the H1 floor assertion (`re.search(r"(?m)^# \S", text)`). Keep `_ALLOW`, `_FORBIDDEN`, `_CLAUSE_PROBES`, `_ALLOWED_IDIOMS`, and the two regex-self-tests UNCHANGED (they validate the regex on literals, independent of path).

- [ ] **Step 6: Run the retargeted locks.** Run: `pytest tests/libs/docs/test_docs_flat_clean.py tests/libs/docs/test_manager_skills_english_only.py tests/libs/docs/test_manager_skills_one_string_one_table.py tests/libs/docs/test_no_trainee_in_skill_sources.py -q`
  Expected: PASS (ai == docs bytes ⇒ identical result). If RED, a glob/path is wrong — fix before moving on (do NOT weaken a floor).

- [ ] **Step 7: Prove the root actually moved.** Run: `grep -nE '/ "docs"|_DOCS' tests/libs/docs/test_docs_flat_clean.py tests/libs/docs/test_manager_skills_english_only.py tests/libs/docs/test_manager_skills_one_string_one_table.py tests/libs/docs/test_no_trainee_in_skill_sources.py`
  Expected: no `docs`-rooted scan remains in these 4 files (only `ai/.../qa-assistant`). Then full default suite: `pytest tests/call_bot tests/libs tests/potential -q` → PASS.

- [ ] **Step 8: Commit.**
  ```bash
  git add tests/libs/docs/test_docs_flat_clean.py tests/libs/docs/test_manager_skills_english_only.py tests/libs/docs/test_manager_skills_one_string_one_table.py tests/libs/docs/test_no_trainee_in_skill_sources.py
  git commit -m "test(docs-reorg): retarget manager-skill locks docs/ -> ai/ (R4)"
  ```

## Task 2: Remove the `ai == docs` byte-identity lock

**Files:**
- Delete: `tests/libs/docs/test_qa_skills_mirror_docs.py`

**Interfaces:**
- Consumes: nothing.
- Produces: the mirror lock gone (its premise — a `docs/` copy of each skill — is deleted later in Task 5; `ai/` is now the single canonical home).

- [ ] **Step 1: Confirm nothing imports it.** Run: `grep -rn "test_qa_skills_mirror_docs" tests/ | grep -v "test_qa_skills_mirror_docs.py:"`
  Expected: no other file imports it (the one-string test imports `english_only`, not this).

- [ ] **Step 2: Delete the file.**
  ```bash
  git rm tests/libs/docs/test_qa_skills_mirror_docs.py
  ```

- [ ] **Step 3: Run the suite.** Run: `pytest tests/libs/docs -q` → PASS (one lock fewer).

- [ ] **Step 4: Commit.**
  ```bash
  git commit -m "test(docs-reorg): drop ai==docs mirror lock (ai is now sole home)"
  ```

## Task 3: Rewrite the structure lock to the new `docs/system/` tree (RED)

**Files:**
- Rewrite: `tests/libs/docs/test_docs_system_structure.py`

**Interfaces:**
- Consumes: the target tree from the Path mapping reference.
- Produces: a lock asserting `docs/system/apps/<proj>/**` + `docs/system/libs/<mirror>` exist with content floors; the `ai/` brain-relocation assertions are preserved. Goes GREEN only after Task 4.

- [ ] **Step 1: Rewrite the file.** Keep the `ai/` brain-relocation tests (`test_assistant_prompt_relocated_to_ai`, `test_normalizer_brain_relocated_to_ai`, `test_lab_and_vision_brains_relocated_to_ai`, `test_call_rules_removed`) UNCHANGED — they assert `ai/` (still valid). Replace the `docs/<proj>/system/...` assertions with `docs/system/apps/...` and add `docs/system/libs/...` + floors. New body (additions to the kept ai-tests):
  ```python
  _APPS = _DOCS / "system" / "apps"
  _LIBS = _DOCS / "system" / "libs"

  def test_system_tree_exists() -> None:
      assert _APPS.is_dir() and _LIBS.is_dir(), "docs/system/{apps,libs}/ missing"

  def test_apps_projects_present_and_non_empty() -> None:
      for proj in ("ad_telegram", "call", "lab", "potential", "qa", "webapp", "visa"):
          d = _APPS / proj
          assert d.is_dir(), f"missing docs/system/apps/{proj}/"
          assert list(d.rglob("*.md")), f"docs/system/apps/{proj}/ is empty"

  def test_libs_mirror_files_present() -> None:
      for rel in (
          "llm/engine/pool.md", "llm/engine/surfaces.md",
          "llm/mcp/surface-gate.md", "llm/mcp/tools/read-file-service.md",
          "middleware/dispatcher/logging-events.md", "middleware/feature/group-guard.md",
          "models/laboratory-role.md", "topics/topic-service.md",
      ):
          assert (_LIBS / rel).is_file(), f"missing docs/system/libs/{rel}"

  def test_potential_system_twins_relocated_and_present() -> None:
      sys = _APPS / "potential"
      for stem in ("list", "main-card", "track-a", "track-b", "track-c", "track-d",
                   "terminal", "llm-normalization", "pipeline-overview", "transfer",
                   "redis-keys", "card-modes", "events-catalog", "db-schema", "logging-events"):
          assert (sys / f"{stem}.md").is_file(), f"missing apps/potential/{stem}.md"

  def test_potential_normalizer_twins_present() -> None:
      norm = _APPS / "potential" / "normalizer"
      for stem in ("analyses", "history-scoping", "potential-normalizer-lifecycle", "program-panels"):
          assert (norm / f"{stem}.md").is_file(), f"missing apps/potential/normalizer/{stem}.md"

  _POTENTIAL_SYSTEM_TWINS = (  # content floor — a truncated twin is silent data loss
      "list", "main-card", "track-a", "track-b", "track-c", "track-d", "terminal",
      "llm-normalization", "pipeline-overview", "transfer", "redis-keys",
      "card-modes", "events-catalog", "db-schema", "logging-events",
  )

  def test_potential_system_twins_are_non_empty() -> None:
      sys = _APPS / "potential"
      for stem in _POTENTIAL_SYSTEM_TWINS:
          f = sys / f"{stem}.md"
          assert f.is_file(), f"missing apps/potential/{stem}.md"
          lines = [ln for ln in f.read_text(encoding="utf-8").splitlines() if ln.strip()]
          assert len(lines) >= 10, f"apps/potential/{stem}.md is a stub ({len(lines)} lines) — twin lost"
          assert any(ln.startswith("# ") for ln in lines), f"apps/potential/{stem}.md has no H1"
  ```
  Update the module docstring to describe the `docs/system/{apps,libs}` end-state. Keep `_ROOT`/`_DOCS`.

- [ ] **Step 2: Run it — expect RED.** Run: `pytest tests/libs/docs/test_docs_system_structure.py -q`
  Expected: FAIL (`docs/system/...` does not exist yet) — the kept `ai/` brain tests pass; the new ones fail. This is the intended RED.

- [ ] **Step 3: Commit the RED lock.**
  ```bash
  git add tests/libs/docs/test_docs_system_structure.py
  git commit -m "test(docs-reorg): rewrite structure lock to docs/system/ (RED until moves)"
  ```

## Task 4: Move all system + libs specs into `docs/system/` and repoint internal links (GREEN)

**Files:**
- Move: every `docs/<proj>/system/**` + `docs/visa/**` → `docs/system/apps/<proj>/**` (Path mapping).
- Move: 7 `docs/libs/**` + root `docs/logging-events.md` → `docs/system/libs/<mirror>`.
- Modify (repoint): all relocated files' internal cross-links (rules 1–5); `tests/lab/test_logging_events.py:19` (functional); the 6 production-`.py` COMMENT refs (§3 row 9).

**Interfaces:**
- Consumes: Task 3's structure lock.
- Produces: GREEN structure lock + a clean stale-ref gate.

- [ ] **Step 1: Create the target tree.**
  ```bash
  mkdir -p docs/system/apps docs/system/libs/llm/engine docs/system/libs/llm/mcp/tools \
           docs/system/libs/middleware/dispatcher docs/system/libs/middleware/feature \
           docs/system/libs/models docs/system/libs/topics
  ```

- [ ] **Step 2: Move the app system specs.** For each of `ad_telegram call lab potential qa webapp`: `git mv docs/<proj>/system docs/system/apps/<proj>` (moves the whole `system/` dir incl. `normalizer/`). Verify: `ls docs/system/apps/potential/normalizer/` shows the 4 normalizer twins.

- [ ] **Step 3: Move visa** (flatten `system/` up):
  ```bash
  mkdir -p docs/system/apps/visa
  git mv docs/visa/system/alerts.md docs/system/apps/visa/alerts.md
  git mv docs/visa/system/post-birth.md docs/system/apps/visa/post-birth.md
  git mv docs/visa/system/stay-history.md docs/system/apps/visa/stay-history.md
  rmdir docs/visa/system
  git mv docs/visa/actions docs/system/apps/visa/actions
  git mv docs/visa/girls docs/system/apps/visa/girls
  git mv docs/visa/menu docs/system/apps/visa/menu
  git mv docs/visa/architecture.md docs/system/apps/visa/architecture.md
  git mv docs/visa/database.md docs/system/apps/visa/database.md
  git mv docs/visa/rules.md docs/system/apps/visa/rules.md
  ```

- [ ] **Step 4: Move the libs specs** (per the table): 7 `git mv docs/libs/...` into `docs/system/libs/...` + `git mv docs/logging-events.md docs/system/libs/middleware/dispatcher/logging-events.md`. Then `find docs/libs -type f` must be empty → `rm -r docs/libs` (or `git status` confirms it's gone).

- [ ] **Step 5: Repoint internal cross-links** in every file now under `docs/system/`, applying rules 1–5 (Path mapping reference) in order. Then run the GATE:
  ```bash
  grep -rnE 'docs/(ad_telegram|call|lab|potential|qa|webapp|visa)/|docs/libs/|docs/logging-events\.md' docs/system/ && echo "STALE — keep repointing" || echo "clean"
  ```
  Iterate until it prints `clean`.

- [ ] **Step 6: Repoint the functional test + 6 production-`.py` comment refs** (these are NOT under `docs/system/`, so the gate does not cover them — do them by hand):
  - `tests/lab/test_logging_events.py:19` — `Path("docs/lab/system/logging-events.md")` → `Path("docs/system/apps/lab/logging-events.md")` (functional — the test reads this file).
  - `lab/features/board/panels.py:3` → `docs/system/apps/potential/normalizer/program-panels.md` (comment).
  - `tests/lab/features/board/test_render.py:15` → `docs/system/apps/potential/normalizer/program-panels.md` (comment).
  - `potential/services/report/detailed_rows.py` (lines 4, 14, 569), `summary_tables.py` (lines 1, 132), `templates/detail.py`, `templates/headers.py`, `templates/__init__.py`, `templates/summary.py` — every `docs/qa/system/report.md` → `docs/system/apps/qa/report.md` (comments only; no logic).
  Then verify: `grep -rnE 'docs/(potential|qa|lab)/system/' lab/ potential/ tests/lab/` → no matches.

- [ ] **Step 7: Run the structure lock + functional test — expect GREEN.** Run: `pytest tests/libs/docs/test_docs_system_structure.py tests/lab/test_logging_events.py -q`
  Expected: PASS.

- [ ] **Step 8: Full suite.** Run: `pytest tests/ -q` → 0 failures (cross-cutting move).

- [ ] **Step 9: Commit.**
  ```bash
  git add -A
  git commit -m "docs(docs-reorg): relocate system+libs specs to docs/system/ + repoint links"
  ```

## Task 5: Delete the 31 flat manager specs

**Files:**
- Delete: the 31 `docs/<proj>/<stem>.md` flat manager specs (Context briefing list).
- Modify: `tests/libs/docs/test_docs_system_structure.py` — add a "flat specs gone" floor.

**Interfaces:**
- Consumes: Task 1 (locks already on `ai/`) + Task 2 (mirror lock gone).
- Produces: `ai/` as the single home; `docs/<proj>/` source dirs emptied/removed.

- [ ] **Step 1: Add the flat-gone floor (RED).** Append to `test_docs_system_structure.py`:
  ```python
  def test_flat_manager_specs_deleted() -> None:
      # The 31 manager specs live ONLY under ai/ now; the docs/<proj>/ source dirs are gone.
      for proj in ("ad_telegram", "call", "lab", "potential", "qa", "webapp", "visa", "libs"):
          assert not (_DOCS / proj).exists(), f"docs/{proj}/ should be gone after the reorg"
  ```

- [ ] **Step 2: Run — expect RED.** Run: `pytest tests/libs/docs/test_docs_system_structure.py::test_flat_manager_specs_deleted -q`
  Expected: FAIL (flat specs still present in `docs/potential/` etc.).

- [ ] **Step 3: Delete the 31 flat specs.**
  ```bash
  git rm docs/ad_telegram/ad-intake.md \
         docs/call/access.md docs/call/add-contact.md docs/call/batch-list.md docs/call/calling.md docs/call/disposition.md docs/call/obzvon-guide.md docs/call/phones.md docs/call/refresh.md docs/call/tabs.md docs/call/telephony.md \
         docs/lab/general-board.md docs/lab/intake.md \
         docs/potential/list.md docs/potential/list-filters-search.md docs/potential/list-sorting.md docs/potential/llm-normalization.md docs/potential/main-card.md docs/potential/main-card-buttons.md docs/potential/main-card-subcards.md docs/potential/pipeline-guide.md docs/potential/terminal.md docs/potential/track-a.md docs/potential/track-b.md docs/potential/track-c.md docs/potential/track-d.md docs/potential/transfer.md \
         docs/qa/assistant.md docs/qa/report.md \
         docs/webapp/add-contact.md docs/webapp/edit-form.md
  ```
  Then remove any now-empty source dirs: `for d in ad_telegram call lab potential qa webapp visa; do rmdir docs/$d 2>/dev/null; done` (rmdir only succeeds when empty — a non-empty dir signals a missed file → STOP and investigate).

- [ ] **Step 4: Run — expect GREEN.** Run: `pytest tests/libs/docs -q` → PASS. Then `pytest tests/call_bot tests/libs tests/potential -q` → PASS.

- [ ] **Step 5: Commit.**
  ```bash
  git add -A
  git commit -m "docs(docs-reorg): delete 31 flat manager specs (ai/ is sole home)"
  ```

## Task 6: `scripts/` fold + `dev-setup.md` + ignore/pyproject + compose comments

**Files:**
- Delete: `scripts/probe_lab_document_reader.py`, `scripts/dev_local_bot_api.md`.
- Modify: `.claude/rules/dev-setup.md` (insert the folded section), `pyproject.toml:76` (drop `"scripts/*"` rule), `.gitignore` (drop 3 dead lines), `deployment/compose.dev.yaml:15,32` (repoint comment), `tests/lab/fixtures/documents/README.md:13` (drop probe mention), `scripts/migrate_to_local_bot_api.md` (add uid-1001 note).
- Note: `docs/lab/system/intake.md` script refs (`:277` dev runbook, `:306` probe) were already repointed/cleaned by Task 4's cross-link pass *if* they pointed at moved docs — but these point at `scripts/` files, so handle here: in the RELOCATED `docs/system/apps/lab/intake.md`, change the dev-runbook ref `scripts/dev_local_bot_api.md` → `.claude/rules/dev-setup.md` and drop the `scripts/probe_lab_document_reader.py` mention; leave the two `scripts/migrate_to_local_bot_api.md` refs.

**Interfaces:**
- Consumes: design §4.2 + §4.3 (locked text).
- Produces: `scripts/` holding only `migrate_to_local_bot_api.md`; the dev runbook lives in `dev-setup.md`.

- [ ] **Step 1: Insert the dev section into `.claude/rules/dev-setup.md`** after the `## Running locally` block, using the design §4.3 LOCKED text verbatim:
  ```
  ## Local Bot API server (dev — optional)
  Only to test >20 MB files (УЗИ video) with on-disk paths like prod: a `telegram-bot-api --local`
  container runs beside host uvicorn. The webhook is UNCHANGED (`DOMAIN` → Caddy → uvicorn :8080).
  - `.env.test`: `TELEGRAM_API_ID`/`TELEGRAM_API_HASH` (my.telegram.org),
    `LAB__BOT_API_BASE_URL=http://localhost:8081`, and set BOTH `TG_BOT_API_DIR` and
    `LAB__BOT_API_WORK_DIR` to the SAME absolute host path, `HOST_UID`/`HOST_GID` = your
    `id -u`/`id -g`. **The two dir vars MUST match** — else every intake parks (host must open &
    unlink the exact path `getFile` returns).
  - One-time logOut (DEV token, NEVER prod): `curl ".../bot<DEV_TOKEN>/logOut"` — one-way for ~10 min.
  - Up: `docker compose --env-file .env.test -f deployment/compose.dev.yaml up -d`, then run uvicorn
    as usual. Teardown: same with `down`.
  ```

- [ ] **Step 2: Delete the two `scripts/` files + clean their mentions.**
  ```bash
  git rm scripts/probe_lab_document_reader.py scripts/dev_local_bot_api.md
  ```
  - `pyproject.toml:76` — remove the line `"scripts/*" = ["T201"] # CLI probe/debug tools print to stdout by design`.
  - `tests/lab/fixtures/documents/README.md:13` — delete the `scripts/probe_lab_document_reader.py <path> reads one file ...` bullet.
  - `deployment/compose.dev.yaml:15` — repoint `# One-time dev-bot logOut + full runbook + fallback: scripts/dev_local_bot_api.md` → `.claude/rules/dev-setup.md` (§"Local Bot API server (dev — optional)"); `:32` — the `(see scripts/dev_local_bot_api.md → Fallback)` fallback paragraph: move the fallback `command:`-override note INTO this compose comment (it was §5 of the deleted runbook) so it is not lost.
  - `docs/system/apps/lab/intake.md` — repoint the dev-runbook ref to `.claude/rules/dev-setup.md`; drop the probe mention; keep the two `migrate_to_local_bot_api.md` refs.
  - **(Execute amendment 2026-06-30)** `.env.example:58` ALSO carried a dangling `see scripts/dev_local_bot_api.md` comment (missed in the plan's enumeration; surfaced by Step 5's repo-wide grep). Repointed to `.claude/rules/dev-setup.md` (§"Local Bot API server (dev — optional)") — same doc-pointer class as the compose comment, within the owner's Variant-2 directive.

- [ ] **Step 3: Trim `.gitignore`** — remove the 3 dead lines `unitalk_recorder/.env`, `unitalk_recorder/.env.dev`, `unitalk_recorder/.env.prod`.

- [ ] **Step 4: Add the uid-1001 note to `scripts/migrate_to_local_bot_api.md`** (design §4.2): an in-file note that baking uid-1001 into the `telegram-bot-api` image makes the manual `chown` unnecessary.

- [ ] **Step 5: Verify no dangling script refs.** Run:
  ```bash
  grep -rn "scripts/dev_local_bot_api\|scripts/probe_lab_document_reader" . | grep -v '\.git/'
  ```
  Expected: no matches. Then `pytest tests/call_bot tests/libs tests/potential -q` → PASS (drift-lock `test_docs_flat_clean` etc. unaffected; no test asserts these scripts).

- [ ] **Step 6: Lint the touched config.** Run: `ruff check pyproject.toml` is N/A; instead confirm pyproject parses: `python -c "import tomllib,pathlib; tomllib.loads(pathlib.Path('pyproject.toml').read_text())"` → no error.

- [ ] **Step 7: Commit.**
  ```bash
  git add -A
  git commit -m "chore(docs-reorg): fold dev runbook into dev-setup, drop probe + dead ignores"
  ```

## Task 7: Create the three authoring skills

**Files:**
- Create: `.claude/skills/dev-system-spec/SKILL.md`, `.claude/skills/dev-manager-skill/SKILL.md`, `.claude/skills/dev-ai-brain/SKILL.md`.

**Interfaces:**
- Consumes: design §4.5.1 / §4.5.2 / §4.5.3 (verbatim bodies).
- Produces: three on-demand skills wired in Task 8.

- [ ] **Step 1: Create `dev-system-spec/SKILL.md`** from design §4.5.1 verbatim, replacing every escaped `\`​`` with a plain triple-backtick (the House-structure block).

- [ ] **Step 2: Create `dev-manager-skill/SKILL.md`** from design §4.5.2 verbatim (same fence un-escape).

- [ ] **Step 3: Create `dev-ai-brain/SKILL.md`** from design §4.5.3 verbatim (same fence un-escape).

- [ ] **Step 4: Verify each renders + has valid frontmatter.** Run:
  ```bash
  for s in dev-system-spec dev-manager-skill dev-ai-brain; do
    echo "== $s =="; head -4 .claude/skills/$s/SKILL.md
    grep -cP '\\\x60{3}' .claude/skills/$s/SKILL.md   # escaped fences (backslash+```): MUST be 0
    awk 'BEGIN{c=0} /^```/{c++} END{print "fences:",c}' .claude/skills/$s/SKILL.md  # even count
  done
  ```
  Expected: each has `---` / `name: <skill>` frontmatter, `0` escaped fences (`\x60{3}` = three backticks), an EVEN fence count (balanced).

- [ ] **Step 5: Suite unaffected.** Run: `pytest tests/call_bot tests/libs tests/potential -q` → PASS.

- [ ] **Step 6: Commit.**
  ```bash
  git add .claude/skills/dev-system-spec .claude/skills/dev-manager-skill .claude/skills/dev-ai-brain
  git commit -m "skill(docs-reorg): add dev-system-spec / dev-manager-skill / dev-ai-brain"
  ```

## Task 8: Wire the skills into the cycle + remove CLAUDE spec-sync prose

**Files:**
- Modify: `.claude/rules/process.md` (END gate), `.claude/skills/dev-design/SKILL.md`, `.claude/skills/dev-plan/SKILL.md`, `.claude/skills/dev-execute/SKILL.md`, `.claude/skills/dev-post-work/SKILL.md`, `CLAUDE.md` (delete `## Spec sync`, fix line ~57).

**Interfaces:**
- Consumes: design §4.6 a–e (verbatim).
- Produces: the knowledge-sync obligation living in always-loaded `process.md` + the 3 skills; `CLAUDE.md` slimmed.

- [ ] **Step 1: `process.md` — add the gate** under `## At session END (MANDATORY)` (design §4.6a verbatim), as a new bullet after the existing "Also surface to the owner…" bullet:
  ```
  - **Knowledge-sync gate (before hand-off).** If this session created or changed a feature's
    behaviour, sync its docs to the shipped code before the hand-off — the technical system spec
    (`dev-system-spec`), the manager skill (`dev-manager-skill`), and any LLM-surface brain
    (`dev-ai-brain`). Draft @Design · re-review @Plan · finalize @Execute.
  ```

- [ ] **Step 2: `dev-design` pointer** — append a `**Spec drafting**` paragraph at the END of §9 (after the `**Relocation completeness …**` paragraph): "Draft the feature's docs with the design — system spec (`dev-system-spec`), manager skill (`dev-manager-skill`), LLM-surface brain (`dev-ai-brain` — discuss its logic with the OWNER and write it FULLY here)."

- [ ] **Step 3: `dev-plan` pointer** — add a bullet at the end of §4 ("Re-review the design — completeness"): "Re-review the feature's system spec / manager skill / brain — 'what outcome did we miss?' (`dev-system-spec` · `dev-manager-skill` · `dev-ai-brain`)."

- [ ] **Step 4: `dev-execute` pointer** — append a `**Finalize the feature's docs**` paragraph at the END of §6 (pre-hand-off self-audit): "Finalize the system spec, manager skill, and any brain to 100% match shipped code; run each skill's self-review gate (`dev-system-spec` · `dev-manager-skill` · `dev-ai-brain`)."

- [ ] **Step 5: `dev-post-work` re-verify** — add a bullet to §2 (Conditional gates): "- a feature spec/skill/brain touched this phase → re-verify the three doc artifact types against shipped code: run the self-review gate of `dev-system-spec` / `dev-manager-skill` / `dev-ai-brain`." (Keeps the `0→8` step numbering intact — it is a conditional trigger, not a new numbered step.)

- [ ] **Step 6: `CLAUDE.md` — delete the whole `## Spec sync — MANDATORY` section** (current lines 40–44: the SPEC SYNC + ENGLISH SKILLS + ASSISTANT DELIVERY bullets + heading). No replacement, no pointer (design §4.6d).

- [ ] **Step 7: `CLAUDE.md` line ~57 fix** — replace `- Business specs: \`docs/call/\`, \`docs/potential/\`, \`docs/visa/\`, \`docs/webapp/\`. Project rules (auto-loaded): \`.claude/rules/*.md\`.` with `- Manager skills: \`ai/surfaces/qa-assistant/<proj>/skills/\`. System specs: \`docs/system/apps/<proj>/\` + \`docs/system/libs/\`. Project rules (auto-loaded): \`.claude/rules/*.md\`.`

- [ ] **Step 8: Grep CLAUDE.md for any other stale `docs/<proj>` ref.** Run: `grep -nE 'docs/(call|potential|visa|webapp|lab|qa|ad_telegram|libs)/' CLAUDE.md`
  Expected: no matches (lines 40–44 removed, 57 fixed). If any remain, repoint to the new tree.

- [ ] **Step 9: Suite + sanity.** Run: `pytest tests/call_bot tests/libs tests/potential -q` → PASS. Confirm `## Spec sync` is gone: `grep -n "Spec sync" CLAUDE.md` → no match.

- [ ] **Step 10: Commit.**
  ```bash
  git add .claude/rules/process.md .claude/skills/dev-design .claude/skills/dev-plan .claude/skills/dev-execute .claude/skills/dev-post-work CLAUDE.md
  git commit -m "rules(docs-reorg): wire 3 authoring skills into cycle; remove CLAUDE spec-sync"
  ```

## Task 9: Repoint the active `lab3` hand-off cross-links

**Files:**
- Modify: `docs/development/handoff/lab3-manager-wiring.md` (lines ~108–111).

**Interfaces:**
- Consumes: the new tree.
- Produces: the active next-phase hand-off points at live paths.

- [ ] **Step 1: Repoint the references** at lines ~108–111 (in the cycle's pre-authorised `docs/development/`). Exact targets (the last two were ALREADY dead refs — the brains live in `ai/`, not `docs/`):
  - line 108 `docs/potential/track-b.md` (deleted manager) → `ai/surfaces/qa-assistant/potential/skills/potential-track-b/SKILL.md`
  - line 109 `docs/potential/system/track-b.md` → `docs/system/apps/potential/track-b.md`; the `main-card*.md` mention (manager) → `ai/surfaces/qa-assistant/potential/skills/potential-main-card*/SKILL.md`
  - line 110 `docs/lab/system/normalizer/lab-operator.md` → `ai/surfaces/lab-operator/CLAUDE.md` (the lab-operator brain; this docs path never existed — only `doctor-operator.md` does)
  - line 111 `docs/libs/vision/document-reader.md` → `ai/mcp/document-reader/CLAUDE.md` (the read_file brain; docs path is pre-existing dead)

- [ ] **Step 2: Verify no stale path remains in the hand-off.** Run: `grep -nE 'docs/(potential|lab|libs)/(system/|[a-z-]+\.md)|docs/libs/' docs/development/handoff/lab3-manager-wiring.md`
  Expected: no matches (only `docs/system/apps/...` or `ai/...` targets remain). The historical `docs/development/plans/...` lines (104, 117) are frozen records — leave them.

- [ ] **Step 3: Full suite (final cross-cutting check).** Run: `pytest tests/ -q` → 0 failures.

- [ ] **Step 4: Commit.**
  ```bash
  git add docs/development/handoff/lab3-manager-wiring.md
  git commit -m "docs(docs-reorg): repoint active lab3 hand-off cross-links"
  ```

---

## Spec-coverage map (design §3 → task)
| Design §3 row | Change | Task |
|---|---|---|
| 1 | Move system specs → `docs/system/apps/<proj>/` (+ visa) | 4 |
| 2 | Move `docs/libs/**` → `docs/system/libs/<mirror>` | 4 |
| 3 | Move root `logging-events.md` → libs mirror | 4 |
| 4 | Delete 31 flat manager specs | 5 |
| 5 | Delete probe; drop ruff `scripts/*` rule; clean 2 mentions | 6 |
| 6 | Fold dev runbook → `dev-setup.md`; compose comment; delete file; repoint | 6 |
| 7 | `.gitignore` — drop 3 dead `unitalk_recorder/*` | 6 |
| 8 | Rewrite the 6 docs drift-locks (1 delete + 1 rewrite + 4 retarget) | 1, 2, 3, 5 |
| 9 | Repoint 1 functional + 6 code-comment refs | 4 (functional + comments via cross-link pass) |
| 10 | Create 3 authoring skills | 7 |
| 11 | Wire skills + remove CLAUDE prose | 8 |
| — | Cross-link repoint inside moved files (owner directive) | 4, 9 |

**Code-comment repoints (§3 row 9, 6 files — all COMMENT-only, no logic):** done in **Task 4 Step 6** (they live in production `.py`, outside `docs/system/`, so the gate does not cover them — repointed by hand + a dedicated re-grep). R6 pre-existing dead refs (`archive_confirm.py`/`callback_confirm.py`/`finale.py`/`archive_service.py`/`test_compute_finale_preconditions.py` → non-existent `docs/potential/{archive,callback,final}-flow.md`) are explicitly OUT of scope — not touched.

## Self-verify (gate — Plan)
- [x] CONSISTENCY: PASS — every design §3 row maps to a task (coverage map); terminology (`docs/system/apps`, `docs/system/libs`, `ai/.../SKILL.md`) matches the design §4.1 + existing code; the owner's cross-link directive (Variant 2) is encoded as repoint rules + the gate.
- [x] COMPLETENESS: PASS — the mandatory repo-wide path-grep was run; every reference site is classified and tasked (functional test → T4.6; 6 code-comments → T4.5 addendum; internal cross-links → T4.5 + gate; lab3 hand-off → T9) or explicitly out-of-scope with reason (R6 dead refs, historical plans, webapp-rule). No branch/floor left open.
- [x] GRANULARITY: PASS — 9 tasks, each an independently reviewable deliverable ending with suite-green + one commit; no mega-step; no placeholder (every edit names the exact old→new string).
- [x] DEPENDENCY: PASS — topological order: retarget locks (T1) + drop mirror (T2) BEFORE deleting flat specs (T5); rewrite structure lock RED (T3) BEFORE the moves GREEN (T4); flat-gone floor (T5) after moves. No `[P]` tasks (all share the docs tree / test dir).
- [x] TESTABILITY: PASS — each task states the exact `pytest`/`grep` command + expected PASS/FAIL/clean; the stale-ref gate and fence-balance check are concrete commands.
- [x] FRESH-EXECUTOR: PASS — exact paths, the verbatim §4.3/§4.5/§4.6 sources cited by section, the manager-stem lists, and the libs mapping table are all inline; the fence un-escape is an explicit step with a `grep -c '\\```'` == 0 check.
- [x] SAFETY: PASS — moves use `git mv` (reversible via `git revert`); each task commits separately so any task is individually revertible; the only irreversible-feeling action (deletes) is git-tracked. No deploy. `/prove-pure-move md` flagged for Execute.
- [x] RELOCATIONS: PASS — every moved/renamed path was grepped repo-wide (§3 path-grep in the Plan session); every hit is a repoint task or a reasoned out-of-scope (R6 / historical / webapp-rule); no test/fixture/drift-lock/config left on an old path (the functional test, the 6 comments, the structure+content locks, `.gitignore`, `pyproject`, compose comments, and the lab3 hand-off are all tasked).
