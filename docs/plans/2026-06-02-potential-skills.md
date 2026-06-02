# Potential → Skills migration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to implement this plan task-by-task, IN MAIN CONTEXT. Per project `CLAUDE.md`, subagents are FORBIDDEN in Execute. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bring the Потенциальные docs to the exact shape of Обзвон — every flat manager spec becomes a Claude Code Skill (YAML frontmatter, English, ≤500 lines, clean of all technical terms), each feature gets a rich English `system/` twin authored from the live code, and `setup_qa_assistant.sh` loads both topics as Skills (no more eager `rules/` copy).

**Architecture:** Docs + one bash generator + three drift-lock test files only — ZERO production code changes. Each task is TDD: change the locking test (RED), make the docs/script change (GREEN), run the suite. Editorial tasks (writing manager prose / system specs) are bounded by the structural locks (frontmatter present, no technical tokens, ≤500 lines, system twin exists, generator output) plus a per-task acceptance checklist verified against the real code.

**Tech Stack:** Markdown specs, `bash` (`scripts/setup_qa_assistant.sh`), `pytest` (sync structural tests: glob + regex + subprocess sandbox).

---

## Read before executing — MANDATORY

Read these IN MAIN CONTEXT (no subagents) before Task 1:
- `CLAUDE.md`, `.claude/rules/development-plan.md` (end to end), `.claude/rules/templates.md` (bilingual `_t(ru,uz)` rule).
- `docs/plans/2026-06-02-potential-skills-design.md` — this phase's design (all decisions D1–D5, guardrails, accuracy method, quality bar, known-drift list).
- The Обзвон target shape: `docs/call/calling.md` + `docs/call/add-contact.md` + `docs/call/obzvon-guide.md` (manager skills) and their twins `docs/call/system/calling.md` / `docs/call/system/add-contact.md` (system twins: "## Screens ↔ files" table + per-branch detail + cross-links).
- The three drift-lock tests this phase extends: `tests/libs/docs/test_docs_flat_clean.py`, `tests/libs/docs/test_docs_system_structure.py`, `tests/libs/scripts/test_setup_qa_assistant.py`.

### Skill-checklist audit trail (per `.claude/rules/development-plan.md`)
- **READ `python-testing-strategies`** — phase edits 3 pytest drift-lock files; confirmed they are sync structural/subprocess locks (no AsyncMock/fixtures needed).
- **READ `superpowers:writing-plans`** (process) + applied `superpowers:writing-skills` reasoning — manager specs ARE Skills, so the frontmatter `description:` (progressive-disclosure trigger) is a first-class deliverable.
- **SKIP `python-design-patterns` / `python-performance` / `python-idioms` / `python-layered-architecture` / `async-python-patterns` / `error-handling-patterns` / `fastapi-patterns`** — no production code is written (File Map = docs + one bash script + 3 test files).
- **SKIP `postgres-patterns`** — `system/db-schema.md` *documents* the schema; no SQL/query code written.
- **SKIP `redis-patterns` / `structured-logging`** — `system/redis-keys.md` / `system/logging-events.md` document existing keys/events; no Redis/logging code written.
- **SKIP `telegram-features`** — system specs cite callbacks/FSM states but add no bot code.
- **SKIP `docker-patterns` / `docker-networking-images`** — no infra change.
- **SKIP `test-quality`** — existing drift-locks already carry per-clause positive probes + a shrinking ratchet; additions are deterministic structural locks, not logic under mutation.

---

## Hard guardrails (from the design — do NOT violate)
- **Do NOT touch** `docs/potential/system/normalizer/**` or `scripts/setup_potential_normalizer.sh`. The normalizer is a separate build with hardcoded paths.
- **Do NOT edit** `CLAUDE.md`, `.claude/rules/*`, `.claude/settings.json`, `.claude/hooks/*`, `.claude/commands/*`. Do **NOT** add a backlog row (this phase has none; nothing to remove).
- **Manager content NEVER goes into `system/`.** Oversized manager content is split into MORE manager skills, never hidden in `system/`.
- **`system/` is the technical-only twin.** Author it from the LIVE code (design "accuracy method"): trace from `auto_discover` → registered router → callbacks/FSM → services → repos → renderers; document only reachable behaviour; grep usages before documenting (flag dead code, don't describe it as behaviour); cite real file paths; cross-check events/payload-keys/columns against `system/db-schema.md`, `system/events-catalog.md`, `system/logging-events.md`; prefer passing tests as ground truth.
- **Bilingual policy = exactly call (D2):** real buttons/popups as `RU` / `UZ` pairs; card mock-ups RU-only + a `RU/UZ` label table.
- Frontmatter `description:` and all manager prose must themselves be CLEAN (no snake_case / CamelCase / dotted idents / file paths / SCREAMING_SNAKE) — they are scanned by `test_docs_flat_clean.py`.

## Skill / system file map (end state)

**Manager skills (flat `docs/potential/*.md`, each `name: potential-<stem>`):**
`list`, `list-sorting`, `list-filters-search` (list split 3-way), `main-card`, `main-card-buttons`, `main-card-subcards` (main-card split 3-way), `track-a`, `track-b`, `track-c`, `track-d`, `terminal`, `llm-normalization`, `pipeline-guide`, `transfer`. **= 14 manager skills.**

**System twins (`docs/potential/system/*.md`, English, technical):**
NEW: `list.md`, `main-card.md`, `track-a.md`, `track-b.md`, `track-c.md`, `track-d.md`, `terminal.md`, `llm-normalization.md`, `pipeline-overview.md`, `redis-keys.md`, `card-modes.md`, `events-catalog.md`.
REFRESH/TRANSLATE existing: `transfer.md`, `db-schema.md` (Russian → English), `logging-events.md`. **= 15 system files.**

---

## Task 1: Frontmatter on all potential flat specs + generalize the frontmatter clean-test

**Files:**
- Modify: `docs/potential/list.md`, `main-card.md`, `terminal.md`, `track-a.md`, `track-b.md`, `track-c.md`, `track-d.md`, `llm-normalization.md`, `pipeline-guide.md`, `transfer.md` (add YAML frontmatter at the very top).
- Test: `tests/libs/docs/test_docs_flat_clean.py`

- [ ] **Step 1: Generalize the frontmatter test from call-only to call+potential**

In `tests/libs/docs/test_docs_flat_clean.py`, REPLACE `test_call_flat_specs_have_skill_frontmatter` with:

```python
_SKILL_PROJECTS = ("call", "potential")


def test_flat_specs_have_skill_frontmatter() -> None:
    for proj in _SKILL_PROJECTS:
        proj_dir = _DOCS / proj
        if not proj_dir.is_dir():
            continue
        for f in sorted(proj_dir.glob("*.md")):
            text = f.read_text(encoding="utf-8")
            m = _FRONTMATTER.match(text)
            assert m, f"{proj}/{f.name}: missing YAML frontmatter (a SKILL.md needs it)"
            fm = m.group(1)
            name = re.search(r"^name:\s*(\S+)\s*$", fm, re.MULTILINE)
            assert name, f"{proj}/{f.name}: frontmatter missing 'name'"
            assert name.group(1) == f"{proj}-{f.stem}", (
                f"{proj}/{f.name}: name must be '{proj}-{f.stem}', got '{name.group(1)}'"
            )
            desc = re.search(r"^description:\s*(.+\S)\s*$", fm, re.MULTILINE)
            assert desc, f"{proj}/{f.name}: frontmatter missing a non-empty 'description'"
            # setup_qa_assistant.sh builds the specs-index title from the first
            # '# ' heading under `set -euo pipefail`; no H1 aborts the deploy build.
            assert re.search(r"(?m)^# \S", text), f"{proj}/{f.name}: missing a '# ' H1 heading"
```

- [ ] **Step 2: Run it — expect RED**

Run: `python -m pytest tests/libs/docs/test_docs_flat_clean.py::test_flat_specs_have_skill_frontmatter -q`
Expected: FAIL — potential flats have no frontmatter (e.g. `potential/list.md: missing YAML frontmatter`).

- [ ] **Step 3: Add frontmatter to each potential flat spec**

Prepend to each file (above the existing `# ` H1). `name` MUST equal `potential-<filename-stem>`. `description` is one plain-language line describing WHEN the topic is relevant (no technical tokens). Use the call style (see `docs/call/calling.md:3`). Example values:

`list.md`:
```
---
name: potential-list
description: Use when the manager asks how the Потенциальные list reads — the one redrawn message, the row formats (new, active, idle), the action lines and their icons, the expandable note blocks, the overdue ⚠️ mark, and how a woman enters or leaves the list.
---
```
`main-card.md`:
```
---
name: potential-main-card
description: Use for questions about the candidate card itself — the header (name, age, city, BMI, blood/caesarean/children, phones, program), the track lines with their colored circles, what each icon and date means, and the closed-track formats.
---
```
`terminal.md`:
```
---
name: potential-terminal
description: Use when the manager asks how a candidate leaves the pipeline — Archive (🗑 В архив), Return to calling (↩️ В обзвон), and the flight finale (🟢 Улетела / ❌ Не улетела) — the preconfirm grids, reasons, confirmation cards, and what happens after.
---
```
`track-a.md`: `name: potential-track-a` — description about 🌙 Period + 💊 Coke.
`track-b.md`: `name: potential-track-b` — description about 🧪 Analyses + 🥼 1st doctor + 🤒 Treatment + 🥼🥼 2nd doctor.
`track-c.md`: `name: potential-track-c` — description about 🔖 Другое (exclusive waiting reason).
`track-d.md`: `name: potential-track-d` — description about 💉 DIF + ✈️ Flight.
`llm-normalization.md`: `name: potential-llm-normalization` — description about writing/normalizing a reason note (confirm / correct / cancel, clarification, errors).
`pipeline-guide.md`: `name: potential-pipeline-guide` — description about the big-picture pipeline and manager behaviour rules.
`transfer.md`: `name: potential-transfer` — description about 🔄 Передать (transfer a candidate to another manager).

For `main-card.md` ONLY: also replace the junk H1 `# Главная карточка кандидатки —  + S23b + S23c applied` with a clean English H1 `# The candidate card — main card` (it is fully rewritten in Task 7; this keeps the H1 check green now). Do NOT clean its body here — it stays in `_KNOWN_DIRTY` until Task 7.

NOTE: descriptions must be CLEAN — no `track_b`, no `main-card.md`, no `compute_card_mode`. Write "the second doctor", "the card", "the program type" etc.

- [ ] **Step 4: Run the whole clean-test file — expect GREEN**

Run: `python -m pytest tests/libs/docs/test_docs_flat_clean.py -q`
Expected: PASS (frontmatter present everywhere; `_KNOWN_DIRTY` still exempts main-card/terminal/track-b; clean files stay clean — verify no description introduced a forbidden token).

- [ ] **Step 5: Commit**

```bash
git add docs/potential/*.md tests/libs/docs/test_docs_flat_clean.py
git commit -m "docs(potential): add skill frontmatter to flat specs + lock it in clean-test"
```

---

## Task 2: Generator → both projects as Skills, two-section index, assistant prompt; rewrite generator tests

**Files:**
- Modify: `scripts/setup_qa_assistant.sh`
- Modify: `docs/qa/system/assistant-claude.md`
- Test: `tests/libs/scripts/test_setup_qa_assistant.py`

- [ ] **Step 1: Rewrite the generator tests to the new contract (RED)**

In `tests/libs/scripts/test_setup_qa_assistant.py`:

(a) Add helpers near the top:
```python
_SKILL_PROJECTS = ("call", "potential")


def _flat_specs(tmp_path: Path, proj: str) -> set[str]:
    return {p.stem for p in (tmp_path / "docs" / proj).glob("*.md")}


def _all_skill_stems(tmp_path: Path) -> set[str]:
    return {
        f"{proj}-{stem}"
        for proj in _SKILL_PROJECTS
        for stem in _flat_specs(tmp_path, proj)
    }
```

(b) DELETE these now-obsolete tests (no `rules/` dir after the migration):
`test_rules_equal_flat_potential_specs`, `test_no_system_file_leaks_into_rules`, `test_no_rule_content_matches_a_system_file`.

(c) REPLACE `test_call_flat_specs_become_skills_verbatim` with:
```python
def test_flat_specs_become_skills_verbatim(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    for proj in _SKILL_PROJECTS:
        for stem in _flat_specs(tmp_path, proj):
            skill = qa / ".claude" / "skills" / f"{proj}-{stem}" / "SKILL.md"
            assert skill.is_file(), f"missing skill for {proj}-{stem}"
            flat = (tmp_path / "docs" / proj / f"{stem}.md").read_text(encoding="utf-8")
            assert skill.read_text(encoding="utf-8") == flat, (
                f"{proj}-{stem}/SKILL.md is not a verbatim copy of the flat spec"
            )
```

(d) REPLACE `test_skill_dirs_are_exactly_call_specs_plus_index` with:
```python
def test_skill_dirs_are_exactly_specs_plus_index(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    expected = _all_skill_stems(tmp_path) | {"specs-index"}
    assert _skill_dirs(qa) == expected, f"skill dirs drifted: {_skill_dirs(qa) ^ expected}"
```

(e) REPLACE `test_no_system_file_leaks_into_skills` with a both-projects version:
```python
def test_no_system_file_leaks_into_skills(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    skills = _skill_dirs(qa)
    flat_stems = {stem for proj in _SKILL_PROJECTS for stem in _flat_specs(tmp_path, proj)}
    system_only = {
        p.stem
        for p in (tmp_path / "docs").glob("**/system/**/*.md")
        if p.stem not in flat_stems
    }
    leaked = {
        s
        for s in skills
        for proj in _SKILL_PROJECTS
        if s.startswith(f"{proj}-") and s[len(proj) + 1:] in system_only
    }
    assert not leaked, f"system/-only files leaked into skills: {leaked}"
    for forbidden in ("call-db-schema", "potential-db-schema", "potential-redis-keys",
                      "potential-card-modes", "potential-events-catalog",
                      "potential-pipeline-overview"):
        assert forbidden not in skills
```

(f) REPLACE `test_specs_index_lists_every_call_skill` with:
```python
def test_specs_index_has_both_sections_and_lists_every_skill(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    index = qa / ".claude" / "skills" / "specs-index" / "SKILL.md"
    assert index.is_file(), "specs-index skill missing"
    body = index.read_text(encoding="utf-8")
    assert body.startswith("---\nname: specs-index\n"), "specs-index needs frontmatter"
    assert "## Обзвон" in body, "specs-index missing the Обзвон section"
    assert "## Потенциальные" in body, "specs-index missing the Потенциальные section"
    for proj in _SKILL_PROJECTS:
        for stem in _flat_specs(tmp_path, proj):
            assert re.search(
                rf"(?m)^- \*\*{re.escape(proj)}-{re.escape(stem)}\*\* — \S", body
            ), f"specs-index has no titled entry for {proj}-{stem}"
```

(g) ADD a lock that no eager `rules/` dir is shipped any more:
```python
def test_no_rules_dir_created(tmp_path: Path) -> None:
    # Potential no longer eager-loads via .claude/rules/ — it ships as Skills.
    qa = _run_in_sandbox(tmp_path)
    assert not (qa / ".claude" / "rules").exists(), "legacy rules/ dir must be gone"
```

(h) EDIT `test_rerun_is_idempotent`: delete the two `first_rules` / rules-glob lines and their re-run assertions; keep CLAUDE.md + skills + specs-index idempotency checks.

(i) KEEP unchanged: `test_claude_md_built_from_assistant_prompt`, `test_each_skill_is_single_self_contained_file`, `test_script_fails_when_no_call_specs`, `test_settings_deny_list_locks_assistant_read_only`, `test_settings_allows_only_the_skill_tool`.

- [ ] **Step 2: Run generator tests — expect RED**

Run: `python -m pytest tests/libs/scripts/test_setup_qa_assistant.py -q`
Expected: FAIL — script still emits a `rules/` dir and only `call-*` skills; `## Потенциальные` missing.

- [ ] **Step 3: Edit `scripts/setup_qa_assistant.sh`**

(a) Line 12: `SKILL_PROJECTS=(call potential)`.

(b) DELETE the entire legacy rules block (current lines ~21–30): the comment, `rm -rf "$QA_DIR/.claude/rules"`, `mkdir -p "$QA_DIR/.claude/rules"`, and the `for f in "$PROJECT_ROOT"/docs/potential/*.md` copy loop.

(c) Generalise the specs-index. Replace the index-header `{ ... } > SKILL.md` block (lines ~43–53) and the skill loop (lines ~55–68) with a two-section version:
```bash
INDEX_DIR="$QA_DIR/.claude/skills/specs-index"
mkdir -p "$INDEX_DIR"
{
    echo "---"
    echo "name: specs-index"
    echo "description: Start here for any Обзвон or Потенциальные question. This is the table of contents of every topic — read it first to find which topic skill to open, then open that skill by name."
    echo "---"
    echo
    echo "# Topic index — Обзвон & Потенциальные"
    echo
    echo "Find the topic below, then open its skill by name and answer strictly from it."
} > "$INDEX_DIR/SKILL.md"

section_title() {
    case "$1" in
        call) echo "Обзвон" ;;
        potential) echo "Потенциальные" ;;
        *) echo "$1" ;;
    esac
}

skill_count=0
for proj in "${SKILL_PROJECTS[@]}"; do
    {
        echo
        echo "## $(section_title "$proj")"
        echo
    } >> "$INDEX_DIR/SKILL.md"
    for f in "$PROJECT_ROOT"/docs/"$proj"/*.md; do
        [ -f "$f" ] || continue
        base="$(basename "$f" .md)"
        skill="$proj-$base"
        skill_dir="$QA_DIR/.claude/skills/$skill"
        mkdir -p "$skill_dir"
        cp "$f" "$skill_dir/SKILL.md"
        title="$(grep -m1 '^# ' "$f" | sed 's/^# //')"
        echo "- **$skill** — $title" >> "$INDEX_DIR/SKILL.md"
        skill_count=$((skill_count + 1))
    done
done
```
Keep the existing `if [ "$skill_count" -eq 0 ]` fail-loud guard, the `cp ... assistant-claude.md "$QA_DIR/CLAUDE.md"`, and the `settings.json` heredoc (deny `[Edit,Write,Bash,NotebookEdit,Read]`, allow `[Skill]`) unchanged.

- [ ] **Step 4: Edit `docs/qa/system/assistant-claude.md`**

Replace the `## Потенциальные knowledge = rules (already loaded)` section (lines 15–17) with a Skills instruction mirroring the Обзвон one:
```markdown
## Потенциальные knowledge = Skills (open them on demand)

Your Потенциальные knowledge also lives in Skills. For ANY Потенциальные question:
1. Open the `specs-index` skill — it lists every Обзвон and Потенциальные topic.
2. Find the matching Потенциальные topic.
3. Open that one topic skill by name (e.g. `potential-main-card`, `potential-track-b`, `potential-terminal`).
4. Answer strictly from that skill's content. Start at `potential-pipeline-guide` when the question is about the pipeline as a whole.
```
In `## CRITICAL — knowledge boundaries`, change "the обзвон skills and the Потенциальные rules" → "the Обзвон and Потенциальные skills", and "open обзвон skills" → "open the topic skills". (`test_claude_md_built_from_assistant_prompt` still passes — it asserts the copy equals the edited source.)

- [ ] **Step 5: Run generator tests — expect GREEN**

Run: `python -m pytest tests/libs/scripts/test_setup_qa_assistant.py -q`
Expected: PASS (potential flats now ship as `potential-*` skills; index has both sections; no `rules/` dir).

- [ ] **Step 6: Commit**

```bash
git add scripts/setup_qa_assistant.sh docs/qa/system/assistant-claude.md tests/libs/scripts/test_setup_qa_assistant.py
git commit -m "docs(qa): load Потенциальные as Skills (two-section index, drop eager rules copy)"
```

---

## Task 3: Split `list.md` into 3 clean, enriched manager skills

**Files:**
- Modify: `docs/potential/list.md` (becomes §1 only)
- Create: `docs/potential/list-sorting.md`, `docs/potential/list-filters-search.md`
- Test: `tests/libs/docs/test_docs_system_structure.py`

Source content lives in the current `docs/potential/list.md` (already clean English, already had frontmatter from Task 1). The cut lines:
- **`potential-list`** = the intro (visibility 3 conditions, how a contact enters/leaves, how to open) + **§1 List screen** (1.1 header, 1.2 row format, 1.3 name abbreviation, 1.4 month abbreviations, 1.5 relative date, 1.6 action-line catalog, 1.7 idle row, 1.8 active-vs-idle visibility, 1.9 the ⚠️ rule, 1.10 returning from card).
- **`potential-list-sorting`** = **§2 Sorting and grouping** (2.1 the 11 priority groups, 2.2 within-group sorting, 2.3 promotion with filter, 2.4 treatment yielding).
- **`potential-list-filters-search`** = **§3 Filter** + **§4 Search** + **§5 Pagination** + **§6 Empty states** + **§7 Other buttons** + **§8 Switching to Обзвон** + **§9 What is saved between screens**.

- [ ] **Step 1: Add the new-flat-files lock (RED)**

In `tests/libs/docs/test_docs_system_structure.py` add:
```python
def test_potential_list_split_files_exist() -> None:
    d = _DOCS / "potential"
    for stem in ("list", "list-sorting", "list-filters-search"):
        assert (d / f"{stem}.md").is_file(), f"missing flat skill {stem}.md"
```

- [ ] **Step 2: Run it — expect RED**

Run: `python -m pytest tests/libs/docs/test_docs_system_structure.py::test_potential_list_split_files_exist -q`
Expected: FAIL — `list-sorting.md` / `list-filters-search.md` do not exist.

- [ ] **Step 3: Create the three files**

For EACH file: keep the STRICT-RULE banner; add frontmatter `name: potential-<stem>` + a clean `description`; one `# ` English H1; renumber sections starting at 1; add cross-links (`see potential-list-sorting`, `see potential-list-filters-search`, `see potential-main-card`). Move the matching sections verbatim, then **enrich with "why" blocks** per the quality bar (see Task 11 acceptance), keeping each file ≤ 500 lines.

Suggested frontmatter:
- `list.md` — keep from Task 1; refine description to "reading the list".
- `list-sorting.md`:
```
---
name: potential-list-sorting
description: Use when the manager asks why a candidate sits where she does in the list — the priority groups (🆕, ✈️, 💉, 🥼🥼, 🥼, 🤒, 🧪, 💊, 🌙, 🔖, 💤), the order inside a group, how a filter promotes the matched action, and why treatment yields to other actions.
---
```
- `list-filters-search.md`:
```
---
name: potential-list-filters-search
description: Use for the list controls — the 🎯 filter menu and its sub-filters, button colours and popups, 🔍 search, pagination, empty-category messages, 🔄 refresh, switching to Обзвон, and what page/filter/search is kept when returning from a card.
---
```

- [ ] **Step 4: Verify clean + ≤500 + frontmatter + structure locks GREEN**

Run: `python -m pytest tests/libs/docs/ -q`
Expected: PASS. (`test_flat_specs_have_skill_frontmatter` auto-covers the 2 new files; `test_potential_list_split_files_exist` passes; `test_flat_manager_specs_have_no_technical_content` covers them — they must stay clean.)
Also manually confirm: `wc -l docs/potential/list.md docs/potential/list-sorting.md docs/potential/list-filters-search.md` — each ≤ 500.

- [ ] **Step 5: Commit**

```bash
git add docs/potential/list.md docs/potential/list-sorting.md docs/potential/list-filters-search.md tests/libs/docs/test_docs_system_structure.py
git commit -m "docs(potential): split list spec into 3 manager skills (list / sorting / filters-search)"
```

---

## Task 4: Author `system/list.md` (technical twin of the 3 list skills)

**Files:**
- Create: `docs/potential/system/list.md`
- Test: `tests/libs/docs/test_docs_system_structure.py`

**Code sources to read first (trace from the live router):**
`potential/features/potential_pipeline/handlers/list.py`, `filter_menu.py`, `search.py`, `navigate_to_list.py`; renderers `render/list_view.py`, `filter_view.py`, `search_view.py`, `idle_line.py`, `name_format.py`, `weekday.py`, `relative_date.py`, `track_a_list_line.py`, `track_b_list_line.py`, `track_c_list_line.py`, `track_d_list_line.py`; services `services/list_service.py`, `list_cache.py`, `services/track_state/{priority.py, sort_key.py, filter_predicates.py, filter_migration.py}`; models `models/list_page.py`, `card_data.py`.

- [ ] **Step 1: Add the system-twin lock (RED)**

In `test_docs_system_structure.py` add:
```python
def test_potential_system_list_exists() -> None:
    assert (_DOCS / "potential" / "system" / "list.md").is_file()
```
Run: `python -m pytest tests/libs/docs/test_docs_system_structure.py::test_potential_system_list_exists -q` → FAIL.

- [ ] **Step 2: Write `docs/potential/system/list.md`**

English, technical-only. Required structure (mirror `docs/call/system/calling.md`):
1. One-line "Technical twin of the `potential-list*` skills. Source of truth: `potential/` code."
2. **## Screens ↔ files** table (surface → file·function): list message, row line builders per track, idle line, header/weekday, filter overlay, sub-filter overlay, search overlay, pagination, empty states.
3. **## Sort & priority** — the exact priority order and the comparison key (cite `priority.py`, `sort_key.py`); the treatment-yielding rule and where it is computed.
4. **## Filter predicates** — each filter/sub-filter predicate (cite `filter_predicates.py`); the one-contact-one-filter rule; `filter_migration.py` if it maps legacy filters.
5. **## List cache** — `list_cache.py` behaviour (what is cached, invalidation), cross-link `system/redis-keys.md`.
6. **## Return-to-list state** — page/filter/search persistence + empty-list fallback; cross-link `system/redis-keys.md` (`RedisPotentialSession` UI state).
7. **## Notes / dead code** — anything defined-but-unused you found (grep before claiming behaviour).
8. Cross-links to `system/main-card.md`, `system/card-modes.md`, `system/events-catalog.md`.

- [ ] **Step 3: GREEN + full docs suite**

Run: `python -m pytest tests/libs/docs/ -q` → PASS.

- [ ] **Step 4: Commit**

```bash
git add docs/potential/system/list.md tests/libs/docs/test_docs_system_structure.py
git commit -m "docs(potential): author system/list.md technical twin from code"
```

---

## Task 5: Clean+enrich `track-b.md`; author `system/track-b.md`; drop from `_KNOWN_DIRTY`

**Files:**
- Modify: `docs/potential/track-b.md`
- Create: `docs/potential/system/track-b.md`
- Test: `tests/libs/docs/test_docs_flat_clean.py`, `tests/libs/docs/test_docs_system_structure.py`

`track-b.md` is in `_KNOWN_DIRTY` because of technical tokens (`is_retake=True`, `analysis_result(verdict=...)`, `action_scheduled(kind=...)`, `contact_rejected`, `period(WAITING)`, `coke(ACTIVE)`, SCREAMING_SNAKE event names, etc.). All such tokens must move to `system/track-b.md`; the manager spec keeps only what the manager sees.

**Code sources:** `handlers/track_b/*` (submenu_handler, analyses_picker, analyses_submit, analyses_reschedule_flow, analyses_cancel_flow, analyses_result_reschedule_flow, doctor_1st_entry_picker, verdict_ok, verdict_rejected_flow, verdict_treatment_flow, treatment_done_picker, treatment_prolong_flow, treatment_cancel_flow, doctor_2nd_entry_picker, donor_verdict_ok, donor_verdict_rejected_flow, program_choice, sub_card_buttons, dispatcher); renderers `render/sub_analyses_waiting.py`, `sub_analyses_result.py`, `sub_doctor_1st.py`, `sub_donor_verdict.py`, `sub_treatment.py`, `sub_track_b_menu.py`, `track_b_*_line.py`; services `services/analysis_service.py`, `services/track_state/{analysis.py, compute_analyses.py, compute_doctor_1st.py, compute_doctor_2nd.py, compute_treatment.py}`; models `models/{analyses_state.py, doctor_1st_state.py, doctor_2nd_state.py, treatment_state.py}`; templates `track_b_menu.py`, `doctor_1st_templates.py`, `analysis_templates.py`.

- [ ] **Step 1: Remove `track-b` from the ratchet (RED) + add the system lock**

In `test_docs_flat_clean.py` delete `"potential/track-b.md"` from `_KNOWN_DIRTY`.
In `test_docs_system_structure.py` add:
```python
def test_potential_system_track_b_exists() -> None:
    assert (_DOCS / "potential" / "system" / "track-b.md").is_file()
```

- [ ] **Step 2: Run — expect RED**

Run: `python -m pytest tests/libs/docs/ -q`
Expected: FAIL — `track-b.md` now scanned and still has technical tokens; `system/track-b.md` missing. (`test_known_dirty_baseline_only_shrinks` stays green — only `main-card`/`terminal` remain in the set, both still dirty.)

- [ ] **Step 3: Rewrite `docs/potential/track-b.md` clean + enriched**

Replace every technical token with manager language (examples: `is_retake=True` → "a repeat round of analyses"; `analysis_result(verdict=treatment_needed)` → "the doctor prescribes treatment"; `contact_rejected` → "the doctor rejects her"; `period(WAITING)`/`coke(ACTIVE)` → "while her period is awaited / her coke course is active"). Keep all 4 stages, every button, every popup, every outcome, every sub-card, as `RU`/`UZ` pairs with RU-only mock-ups. Add "why" blocks (why treatment can only be started by the doctor; why the 2nd doctor is donor-only and age-gated; why analyses gate on a complete anketa). ≤ 500 lines. Cross-link `potential-main-card-buttons` (the 🧪🥼🤒 submenu) and `potential-llm-normalization`.

- [ ] **Step 4: Author `docs/potential/system/track-b.md`**

English technical twin: **## Screens ↔ files** table; the 4 stage state machines (analyses/doctor-1st/treatment/doctor-2nd) with their `candidate_events` types + payload keys (cross-check `system/events-catalog.md`); the verdict branches (ok / treatment / rejected) and donor verdict; the anketa gate; the `is_retake` retake mechanics; dispatcher routing (empty/active/closed → calendar vs sub-card). **Verify the design's known-drift item:** confirm in code whether `doctor_reject_reused` exists — document the REAL rejection reason path (`contact_rejected` + free `negative_event` text), and flag `doctor_reject_reused` as fictional if absent.

- [ ] **Step 5: GREEN**

Run: `python -m pytest tests/libs/docs/ -q` → PASS. Confirm `wc -l docs/potential/track-b.md` ≤ 500.

- [ ] **Step 6: Commit**

```bash
git add docs/potential/track-b.md docs/potential/system/track-b.md tests/libs/docs/
git commit -m "docs(potential): clean track-b manager skill + author system/track-b.md"
```

---

## Task 6: Clean+enrich `terminal.md`; author `system/terminal.md`; drop from `_KNOWN_DIRTY`

**Files:**
- Modify: `docs/potential/terminal.md`
- Create: `docs/potential/system/terminal.md`
- Test: `tests/libs/docs/test_docs_flat_clean.py`, `tests/libs/docs/test_docs_system_structure.py`

Technical tokens to strip from `terminal.md`: `available_from`, `cesarean_count`, `children_count`, the negative event-type code names (`dif_skipped`, `not_flown`, `contact_rejected`, `stopped_coke`, `period_cancelled`, `no_show`, `other_cancelled`, `not_treated`, `reason_code`), `analysis_result(...)`/`analysis_donor_result(...)`, `ACTION_CANCELLED`, the table word `contacts`, and the empty technical headers §1.6 "Archive event" / §2.5 "Return event".

**Code sources:** `handlers/archive/{archive_flow.py, auto_criteria.py}`, `handlers/callback/return_flow.py`, `handlers/track_d/{fly_ok_picker.py, not_flown_flow.py}` (flight finale), renderers `render/archive_confirm.py`, `callback_confirm.py`, `neg_event_line.py`, services `services/{archive_service.py, callback_service.py}`, `services/track_state/finality.py`, templates `templates/{archive_flow.py, callback_flow.py}`, plus `call_bot`-side trash/recall for "what happens after return" (cross-link `system/db-schema.md`).

- [ ] **Step 1: Remove `terminal` from the ratchet (RED) + add the system lock**

Delete `"potential/terminal.md"` from `_KNOWN_DIRTY`. Add:
```python
def test_potential_system_terminal_exists() -> None:
    assert (_DOCS / "potential" / "system" / "terminal.md").is_file()
```
Run `python -m pytest tests/libs/docs/ -q` → FAIL (terminal scanned + dirty; system file missing).

- [ ] **Step 2: Rewrite `terminal.md` clean + enriched**

Replace event-type names with manager language ("the last negative outcome on her card"), auto-criteria with plain numbers ("2 or more caesareans", "no children", "age under 18 or over 38"), and "returns to the calling queue in 30 days" prose (no `available_from`). Keep both preconfirm grids, all button colours/popups, both confirmation cards, the flight finale (🟢 Улетела / ❌ Не улетела), the in-program 3-button card, the back-navigation table, and the doctor-rejected special rules. Add "why" blocks (why archive is permanent and discussed with management first; why doctor-rejected blocks Return but allows Archive; why a returned woman comes back as 🆕). Move §1.6/§2.5 technical event detail to the system twin. ≤ 500 lines.

- [ ] **Step 3: Author `docs/potential/system/terminal.md`**

English technical twin: **## Screens ↔ files** table; the archive flow (preconfirm grid → reason source: ready/own/auto-criteria → confirm → `candidate_events` written + trash copy via `call_bot` RPC, cross-link `system/db-schema.md`); the return flow (event + `available_from = today+30d` + assigned cleared); the flight finale events; `finality.py` rules. **Verify the design's known-drift items:** confirm the auto-criteria thresholds in `auto_criteria.py`; confirm the `reason_code` label map is the near-dead fallback (grep usage) and describe it as rarely reached; confirm the real "📋 Готовая" reason is the last negative event text.

- [ ] **Step 4: GREEN**

Run: `python -m pytest tests/libs/docs/ -q` → PASS. `wc -l docs/potential/terminal.md` ≤ 500.

- [ ] **Step 5: Commit**

```bash
git add docs/potential/terminal.md docs/potential/system/terminal.md tests/libs/docs/
git commit -m "docs(potential): clean terminal manager skill + author system/terminal.md"
```

---

## Task 7: Translate + rewrite + split `main-card.md` into 3 clean skills; author `system/main-card.md`; add the ≤500-line lock

**Files:**
- Delete content of / rewrite: `docs/potential/main-card.md` (becomes the structure skill)
- Create: `docs/potential/main-card-buttons.md`, `docs/potential/main-card-subcards.md`, `docs/potential/system/main-card.md`
- Test: `tests/libs/docs/test_docs_flat_clean.py`, `tests/libs/docs/test_docs_system_structure.py`

`main-card.md` is the worst offender: mixed Russian + a code/S-number changelog full of variable names, file paths, DB columns, state-machine names. ALL technical detail goes to `system/main-card.md` (and the relevant track system files); the 3 manager skills are clean English.

**Section → skill mapping (manager-facing parts only; everything technical → system):**
- **`potential-main-card`** (structure): §1 header (auto-hide, phone block markers, program line), §1.1–1.3 body track lines + the four status circles (🟡 on-time / 🟠 overdue / 🟢 repeat-after-success / ❌ repeat-after-failure) + 🔴 doctor-rejection + closed-track formats + coke counter, §1.4 donor-verdict effective program, §4 date-format rules, §6 emoji palette, §25 the tab bar above the card (brief, cross-link `call-tabs`).
- **`potential-main-card-buttons`** (keyboard): §2.1 standard 10-button keyboard, §2.1.0a mode-based visibility (NORMAL vs in-program), §2.1.0b/0c three-colour rules, §2.1.0d blocking popups, §2.1.0e Track B submenu, §2.1.1 pre-analyses gate (manager-facing), §2.1.2 archive/return colours, §2.1.0f BMI formatting, §12 back/cancel position, §27.1 success popup-toasts, §27.2 submenu cleanup, §26.2 the 🌙💊 submenu.
- **`potential-main-card-subcards`** (sub-cards & flows): §3.1 universal sub-card header, §3.2 LLM-failure surface (brief, cross-link `potential-llm-normalization`), §3.2a clarification cancel, §3.3 sub-card status circles, §5 compound flows (manager-facing), §11 coke Готово → calendar, §13 sub-card blockquotes, §21 flow-screen layout, §22 processing toast, §23 completion buttons (🟢), §24 date-picker on positive actions, §26 one-action-per-click, §27.3/27.4 preconfirm/confirmation UX, §29 card-always-at-bottom.

**Pure-technical sections → `system/main-card.md` (or the noted track twin):** §7 business rules (HTML/`callback_data`), §8 calendar navigation internals, §10 `entry_thread_id`, §15/§16 DIF/flight reschedule internals (also in `system/track-d.md`), §17 fire-and-forget renders, §19 styled_button, §20 webapp_url, §26.5 dropped unique indexes (also `system/db-schema.md`), §27.7 the PeriodState/CokeState split (also `system/track-a.md`), §27.8 negative-events renderer (also `system/events-catalog.md`).

**Code sources:** renderers `render/main_card.py`, `header.py`, `bmi.py`, `program_line.py`, `track_line.py`, `track_a_line.py`, `track_b_line.py`, `track_c_line.py`, `track_d_line.py`, `full_text_block.py`, `formatting.py`, `keyboard_parts.py`, sub-card renderers; services `services/card_service.py`, `services/track_state/card_mode.py`; handlers `handlers/card.py`; `services/webapp_card_rerender.py` (§28).

- [ ] **Step 1: RED — locks for the new flats, the system twin, the ≤500 line cap, and the ratchet**

In `test_docs_system_structure.py` add:
```python
def test_potential_main_card_split_files_exist() -> None:
    d = _DOCS / "potential"
    for stem in ("main-card", "main-card-buttons", "main-card-subcards"):
        assert (d / f"{stem}.md").is_file()


def test_potential_system_main_card_exists() -> None:
    assert (_DOCS / "potential" / "system" / "main-card.md").is_file()
```
In `test_docs_flat_clean.py` delete `"potential/main-card.md"` from `_KNOWN_DIRTY` (it becomes the only remaining ratchet entry — verify the set is now empty; if empty, also delete `test_known_dirty_baseline_only_shrinks` and `_KNOWN_DIRTY`, and simplify `test_flat_manager_specs_have_no_technical_content` to drop the `if _key(f) in _KNOWN_DIRTY: continue` guard). Add the line-cap lock:
```python
def test_skill_specs_under_500_lines() -> None:
    for proj in ("call", "potential"):
        d = _DOCS / proj
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.md")):
            n = len(f.read_text(encoding="utf-8").splitlines())
            assert n <= 500, f"{proj}/{f.name}: {n} lines > 500 (skill limit) — split it"
```

- [ ] **Step 2: Run — expect RED**

Run: `python -m pytest tests/libs/docs/ -q`
Expected: FAIL — `main-card-buttons.md`/`main-card-subcards.md`/`system/main-card.md` missing; `main-card.md` still 686 lines + dirty.

- [ ] **Step 3: Write the 3 manager skills (clean English, enriched, ≤500 each)**

Create all three with frontmatter (`name: potential-main-card` / `potential-main-card-buttons` / `potential-main-card-subcards`), STRICT-RULE banner, English H1, RU/UZ pairs, RU-only mock-ups, "why" blocks, cross-links among themselves and to `potential-track-a/b/c/d`, `potential-terminal`, `potential-llm-normalization`. Descriptions (clean, no tokens), e.g.:
```
---
name: potential-main-card-buttons
description: Use when the manager asks about the buttons on the candidate card — the ten-button keyboard, which buttons are blue / green / red and why, the popups that block an action, the 🌙💊 and 🧪🥼🤒 submenus, and the buttons shown once she is in the program.
---
```

- [ ] **Step 4: Author `docs/potential/system/main-card.md`**

English twin: **## Screens ↔ files** table; the card-render pipeline (header builder, track-line builders, keyboard builder); the three-colour rule priority table with the exact predicates (cite `card_service.py` / `card_mode.py` — cross-link `system/card-modes.md`); the anketa-complete check (the 8 fields); §28 webapp save → re-render conditions (`webapp_card_rerender.py`); and a **## Technical-only detail** section absorbing main-card §7/§8/§10/§17/§19/§20 (calendar nav, fire-and-forget, styling, `callback_data` budget). Cross-link `system/track-a.md` (PeriodState/CokeState split), `system/track-d.md` (reschedule internals), `system/events-catalog.md`.

- [ ] **Step 5: GREEN + line check**

Run: `python -m pytest tests/libs/docs/ -q` → PASS.
Run: `wc -l docs/potential/main-card.md docs/potential/main-card-buttons.md docs/potential/main-card-subcards.md` — each ≤ 500.

- [ ] **Step 6: Commit**

```bash
git add docs/potential/main-card.md docs/potential/main-card-buttons.md docs/potential/main-card-subcards.md docs/potential/system/main-card.md tests/libs/docs/
git commit -m "docs(potential): rewrite+split main-card into 3 skills + author system/main-card.md + lock ≤500 lines"
```

---

## Task 8: Enrich the already-clean manager skills + author their system twins

**Files:**
- Modify (enrich "why" + verify coverage): `docs/potential/track-a.md`, `track-c.md`, `track-d.md`, `llm-normalization.md`, `pipeline-guide.md`, `transfer.md`
- Create: `docs/potential/system/track-a.md`, `system/track-c.md`, `system/track-d.md`, `system/llm-normalization.md`, `system/pipeline-overview.md`
- Modify: `docs/potential/system/transfer.md` (refresh from code)
- Test: `tests/libs/docs/test_docs_system_structure.py`

These manager specs are already clean English (Task 1 gave them frontmatter). Here: verify each against the live code for 100% coverage, add "why" blocks, and author the technical twin. Keep each manager spec ≤ 500 (all are well under today).

**Code sources per feature:**
- track-a: `handlers/track_a/*`, `render/sub_period.py`, `sub_coke.py`, `track_a_line.py`, `sub_track_a_menu.py`, `services/period_service.py`, `services/track_state/{period.py, coke_counter.py}`, `models/{period_enums.py, track_state.py}`.
- track-c: `handlers/track_c/*`, `render/sub_other.py`, `track_c_line.py`, `services/other_service.py`, `services/track_state/other.py`, `templates/track_c.py`.
- track-d: `handlers/track_d/*`, `render/sub_dif.py`, `sub_final_new.py`, `track_d_line.py`, `services/{dif_service.py, finale_service.py}`, `services/track_state/{dif.py, finale_preconditions.py}`, `models/finale.py`, `templates/track_d.py`.
- llm-normalization: `libs/flows/text_input_cli.py`, `libs/services/claude_process_manager.py`, `potential/providers/normalizer.py`, `render/llm_error_banner.py`, `flow_screen.py`, `templates/llm_error_banner.py`, `libs/middleware/dialog/normalizer_kill.py`. (Cross-link only — `system/normalizer/**` is OUT OF SCOPE, never edited.)
- pipeline-overview: `call_bot/services/pipeline_entry.py` (the wired entry points — design known-drift), `potential/services/batch_cleanup.py`, `services/track_state/{fresh_cycle.py, fold.py}`, `auto_discover`/router registration.
- transfer: `handlers/transfer_flow.py`, `services/reassign_service.py`, `templates/transfer.py`.

- [ ] **Step 1: RED — add the five system-twin locks**

In `test_docs_system_structure.py` add:
```python
def test_potential_per_feature_system_twins_exist() -> None:
    sys = _DOCS / "potential" / "system"
    for stem in ("track-a", "track-c", "track-d", "llm-normalization",
                 "pipeline-overview", "transfer"):
        assert (sys / f"{stem}.md").is_file(), f"missing system/{stem}.md"
```
Run it → FAIL (the 5 new twins missing; `transfer.md` already exists).

- [ ] **Step 2: Enrich the 6 manager specs**

For each, read the code, confirm every screen/button/popup/outcome is present (fill gaps), and add "why" blocks. For `pipeline-guide.md` confirm the manager-behaviour rules still match (it is business guidance, code-light). Keep clean + ≤500.

- [ ] **Step 3: Author the system twins**

Each: **## Screens ↔ files** table + state machine / events / payload keys + branch detail + cross-links. For `system/pipeline-overview.md`: document the CURRENT wired pipeline entry points (verify against `call_bot/services/pipeline_entry.py` — the design flagged this), the `pipeline_added_at` denormalization, fresh-cycle re-entry, and the event-fold overview (cross-link `system/events-catalog.md`). For `system/transfer.md`: refresh the existing file from `transfer_flow.py` + `reassign_service.py` (it currently lists only the `contact_reassigned` event — add the screens↔files table + the "all active managers except current" rule).

- [ ] **Step 4: GREEN**

Run: `python -m pytest tests/libs/docs/ -q` → PASS.

- [ ] **Step 5: Commit**

```bash
git add docs/potential/track-a.md docs/potential/track-c.md docs/potential/track-d.md docs/potential/llm-normalization.md docs/potential/pipeline-guide.md docs/potential/transfer.md docs/potential/system/ tests/libs/docs/test_docs_system_structure.py
git commit -m "docs(potential): enrich clean manager skills + author per-feature system twins"
```

---

## Task 9: Translate `system/db-schema.md` to English + refresh `system/logging-events.md`

**Files:**
- Modify: `docs/potential/system/db-schema.md` (Russian → English, drop the stale OUTDATED banner, refresh from migrations)
- Modify: `docs/potential/system/logging-events.md` (refresh)
- Test: (covered by existing `test_potential_system_files_relocated`; no new lock needed)

**Code sources:** `db/migrations/potential/*.sql`, `potential/models/*`, `repositories/*`. Cross-check every documented column/type/event against the live migrations.

- [ ] **Step 1: Rewrite `system/db-schema.md` in English**

Remove the `> ⚠️ OUTDATED — pending S14–S18 rewrite` banner and all references to old phase-design docs as the source of truth — THIS file is now the source of truth. Translate headings/prose to English. Verify each table/column against `db/migrations/potential/*.sql` (and `.claude/rules/database.md` project-specific tables: `candidate_events`, `contacts.pipeline_added_at`). Keep it accurate to the LIVE schema only.

- [ ] **Step 2: Refresh `system/logging-events.md`**

Already English; verify each event still matches the emitting code paths (grep the `event` names). Leave the normalizer/QA sections as-is.

- [ ] **Step 3: GREEN**

Run: `python -m pytest tests/libs/docs/ -q` → PASS (no token scan on `system/`; structure lock unchanged).

- [ ] **Step 4: Commit**

```bash
git add docs/potential/system/db-schema.md docs/potential/system/logging-events.md
git commit -m "docs(potential): translate system/db-schema.md to English + refresh logging-events"
```

---

## Task 10: Author cross-cutting system files — redis-keys, card-modes, events-catalog

**Files:**
- Create: `docs/potential/system/redis-keys.md`, `system/card-modes.md`, `system/events-catalog.md`
- Test: `tests/libs/docs/test_docs_system_structure.py`

**Code sources:**
- redis-keys: `potential/repositories/redis_potential_session.py`, `potential/providers/potential_session.py` (key builder, UI-state fields, TTLs).
- card-modes: `potential/services/track_state/card_mode.py` (`compute_card_mode`), `finality.py` — the modes (NORMAL, in-program, doctor-rejected) and how each is derived from events.
- events-catalog: `potential/models/candidate_event.py`, `models/enums.py`, `repositories/candidate_events_repo.py`, `services/track_state/fold.py` — every `event_type`, its payload keys, and how the fold reconstructs state.

- [ ] **Step 1: RED — add the cross-cutting lock**

In `test_docs_system_structure.py` add:
```python
def test_potential_cross_cutting_system_files_exist() -> None:
    sys = _DOCS / "potential" / "system"
    for stem in ("redis-keys", "card-modes", "events-catalog"):
        assert (sys / f"{stem}.md").is_file(), f"missing system/{stem}.md"
```
Run it → FAIL.

- [ ] **Step 2: Author the three files (English, technical)**

Mirror `docs/call/system/redis-keys.md` for the redis-keys layout. `events-catalog.md` is the single source for every `candidate_events` type + payload schema (cross-checked with `system/db-schema.md` and `system/logging-events.md`); the per-track system twins reference it instead of re-listing events. `card-modes.md` documents `compute_card_mode` and is referenced by `system/main-card.md`. **Verify the design's known-drift "5 misses → archived 2 months" item here or in `system/pipeline-overview.md`:** document the ACTUAL recall behaviour (the recall predicate has no such status check), not the broken intent.

- [ ] **Step 3: GREEN**

Run: `python -m pytest tests/libs/docs/ -q` → PASS.

- [ ] **Step 4: Commit**

```bash
git add docs/potential/system/redis-keys.md docs/potential/system/card-modes.md docs/potential/system/events-catalog.md tests/libs/docs/test_docs_system_structure.py
git commit -m "docs(potential): author cross-cutting system specs (redis-keys, card-modes, events-catalog)"
```

---

## Task 11: FINAL spec-sync — coverage audit, known-drift confirmation, run the real generator

**Files:** all `docs/potential/*.md` + `docs/potential/system/*.md` (touch-ups only); no test changes expected.

This is the phase's mandated FINAL task (per `.claude/rules/development-plan.md` §2): both specs of every feature match shipped behaviour 100%.

- [ ] **Step 1: Coverage + quality audit of every manager skill**

For each of the 14 manager skills, read end-to-end and confirm the quality bar from the design:
- 100% coverage — every screen, button, popup, outcome, branch, plus empty/error states.
- Plain manager language; all real Telegram strings as `RU`/`UZ` pairs; card mock-ups RU-only + a `RU/UZ` label table.
- A "why" on every non-trivial rule (what, then why, then why-this-way).
- Screen mock-ups in fences; cross-links between skills.
Fix any gap in place.

- [ ] **Step 2: Confirm all four known-drift items are documented as the REAL behaviour**

- `doctor_reject_reused` is fictional → `system/track-b.md` / `system/terminal.md` document the real rejection path.
- "5 misses → archived 2 months" is a no-op → `system/pipeline-overview.md` / `system/card-modes.md` document the actual recall behaviour.
- `reason_code` label map is near-dead → `system/terminal.md` describes it as rarely reached.
- Pipeline entry points → `system/pipeline-overview.md` lists the CURRENT wired set.

- [ ] **Step 3: Run the full doc + generator suite**

Run: `python -m pytest tests/libs/docs/ tests/libs/scripts/test_setup_qa_assistant.py -q`
Expected: PASS (all locks green: frontmatter, no-technical-content, ≤500 lines, system twins exist, generator output with two-section index and no `rules/` dir).

- [ ] **Step 4: Run the real generator and eyeball the output**

Run: `bash scripts/setup_qa_assistant.sh`
Then verify by listing (do NOT commit `qa-assistant/` if it is gitignored — check `git status` first):
- `qa-assistant/.claude/skills/` contains every `call-*` and `potential-*` skill + `specs-index`, and NO `qa-assistant/.claude/rules/` dir.
- `qa-assistant/.claude/skills/specs-index/SKILL.md` has `## Обзвон` and `## Потенциальные` sections, every skill listed with a title.
Run: `git status` — confirm only intended files changed.

- [ ] **Step 5: Final full test run**

Run: `python -m pytest tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: PASS (no regression elsewhere).

- [ ] **Step 6: Commit any touch-ups**

```bash
git add docs/potential/
git commit -m "docs(potential): final spec-sync — coverage audit + known-drift confirmation"
```

---

## Self-review (run by the author of this plan)

**Spec coverage vs the design:**
- D1 English everywhere → Tasks 7 (main-card translate) + 9 (db-schema translate); all new prose English. ✓
- D2 bilingual policy → every manager-spec task requires RU/UZ pairs + RU-only mock-ups. ✓
- D3 system twins for every feature → Tasks 4,5,6,7,8,9,10 author all 15 system files. ✓
- D5 "why" blocks → enrichment in Tasks 3,5,6,7,8 + audited in Task 11. ✓
- Oversized split (list 672 → 3, main-card 686 → 3) → Tasks 3, 7; ≤500 lock added Task 7. ✓
- Cross-cutting separate files (redis-keys/card-modes/events-catalog) → Task 10. ✓
- specs-index one index, two sections → Task 2. ✓
- Script: `SKILL_PROJECTS=(call potential)`, drop rules block, two-section index, assistant prompt → Task 2. ✓
- Normalizer untouched → no task edits `system/normalizer/**` or `setup_potential_normalizer.sh`; guardrail stated. ✓
- Known-drift confirmations → Tasks 5,6,8,10 + Task 11 audit. ✓
- No `CLAUDE.md`/`.claude/*` edits; no backlog row → guardrails; none added. ✓

**Placeholder scan:** test/script steps contain full code; editorial steps give exact code-source file lists + section outlines + acceptance checks (no "TBD"). ✓

**Consistency:** test names referenced after rename (`test_flat_specs_have_skill_frontmatter`, `test_skill_dirs_are_exactly_specs_plus_index`, `test_specs_index_has_both_sections_and_lists_every_skill`, `test_no_rules_dir_created`, `test_skill_specs_under_500_lines`) are introduced before use; `_SKILL_PROJECTS`/`_flat_specs`/`_all_skill_stems` helpers defined in Task 2 Step 1. Skill `name` always `potential-<stem>`; flat-file stems match split names. ✓
