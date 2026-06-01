# Call-Skills-Rewrite Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the in-bot ❓ assistant explain the *entire* обзвон surface (100%, manager-clean) by rewriting `docs/call/` into a 9-skill manager layer + system twins, and switch обзвон's knowledge delivery from eager "rules" to Claude Code **Skills** (progressive disclosure) — while `potential` stays on rules untouched.

**Architecture:** Documentation + assistant-infrastructure only — **zero bot code changes**. Each обзвон feature owns a PAIR: a flat `docs/call/<x>.md` (manager spec = self-contained `SKILL.md` with YAML frontmatter) + `docs/call/system/<x>.md` (technical twin). `setup_qa_assistant.sh` becomes generic: it copies every flat manager spec of `SKILL_PROJECTS=(call)` into `qa-assistant/.claude/skills/call-<basename>/SKILL.md`, auto-builds a `specs-index` skill, and grants `allow:["Skill"]`; the `potential` → `.claude/rules/` copy stays byte-for-byte. Two drift-lock tests enforce the contract.

**Tech Stack:** Markdown (manager prose: English; bot strings: verbatim RU + UZ), Bash (`setup_qa_assistant.sh`), pytest (drift-lock tests, sync subprocess+tmp_path sandbox). Source of truth is the **code** (`call_bot/`) — the design audit already resolved every code-vs-doc conflict.

---

## Read before executing — audit trail (MANDATORY)

The whole phase touches only: one Bash script, two pytest drift-lock tests, and Markdown docs. No bot Python, no SQL queries, no async, no handlers, no Telegram API surface, no Redis/Docker code. Skill decisions:

**Skills READ (relevant):**
- `python-testing-strategies` — phase rewrites two drift-lock tests; confirmed the sandbox pattern (subprocess + `tmp_path` copytree, **sync** tests — no `@pytest.mark.asyncio`, no async fixtures), AAA structure, one-concept-per-test.
- `test-quality` — drift-lock tests must be mutation-resistant: dropping an `allow` entry, leaking a `system/` file, a missing skill, or a bundled sub-file must each turn a test RED. Drove the strong set-equality + belt-and-braces assertions in Tasks 2–3.

**Skills SKIPPED (proof):**
- `python-design-patterns` — no new classes/abstractions; only docs + bash + two test files.
- `python-performance` — no perf-sensitive code path touched.
- `postgres-patterns` — no SQL written; `system/db-schema.md` *documents* the existing schema, it does not add queries.
- `python-layered-architecture` — no module placement / layer-boundary changes.
- `python-idioms` — no production Python; test edits are filesystem assertions, not domain logic.
- `async-python-patterns` — no async code in scope.
- `error-handling-patterns` — no error-handling code; the bash script already uses `set -euo pipefail`.
- `fastapi-patterns` — no API routes touched.
- `docker-patterns` / `docker-networking-images` — no Docker/compose changes.
- `redis-patterns` — `system/redis-keys.md` documents existing keys; no redis-py code.
- `telegram-features` — no bot/aiogram code; specs only *quote* existing, shipped behaviour.
- `structured-logging` — no logging code; `system/log-module-tag.md` is verified unchanged.

**Also read in main context:** `CLAUDE.md`, `.claude/rules/development-plan.md` (end to end), `.claude/rules/{templates,handlers,middleware,logging,error-handling,testing}.md`, the design `docs/plans/2026-06-01-call-skills-rewrite-design.md` (the detail catalog), the exemplar `docs/potential/list.md` + `docs/potential/pipeline-guide.md`, both test files, `docs/qa/system/assistant-claude.md`, and all 11 `docs/call/trainee/*.md` + 8 `docs/call/system/*.md` source files. Bot strings below were grepped from `call_bot/` and are verbatim-verified.

---

## Hard constraints (do not violate)

- **FORBIDDEN to edit:** `CLAUDE.md`, `.claude/rules/*.md`, `.claude/settings.json`, `.claude/hooks/*`, `.claude/commands/*`. The owner already updated the governance rules. The ONLY allowed `development-plan.md` touch is deleting the finished phase row at completion.
- **EDITABLE this phase:** `docs/call/**`, `docs/qa/system/assistant-claude.md`, `scripts/setup_qa_assistant.sh`, `tests/libs/scripts/test_setup_qa_assistant.py`, `tests/libs/docs/test_docs_flat_clean.py`, and this plan / the design doc.
- **Spec PAIR law:** flat `docs/call/<x>.md` = MANAGER (what the person sees + every outcome; English prose + verbatim RU/UZ; **zero** code/file/DB/variable terms). `docs/call/system/<x>.md` = SYSTEM (all technical detail). *What the manager never sees on screen gets NO manager spec* (engine-only → `system/` only: `batch-distribution`, `db-schema`).
- **Manager-spec cleanliness:** the flat-clean scanner runs over the WHOLE flat file (frontmatter included). It forbids: ```` ```lang ```` fences, `snake_case`, `word(` function-calls (no space before `(`), `CamelCase`, `a.b` dotted lowercase idents, `a/b.ext` paths, `SCREAMING_SNAKE`, and the literal tokens `Redis`/`Dishka`/`jsonb`/`RPC`/`## Файлы`. Allowed: bare ```` ``` ```` mock-up fences, inline-backtick button labels, single-word ALL-CAPS (RU/UZ/HTML), and the stripped product tokens `WhatsApp`/`WebApp`/`wa.me`/`t.me`. Write **"Mini App"** (two words — `MiniApp` would trip CamelCase), **"international format with +"** (not `E.164`), **"система звонков"/"телефония"** (not `Unitalk`/`SIP` in prose — but you MAY quote a bot message that contains "SIP" verbatim, e.g. `🛑 Ваш SIP номер не работает`).
- **Out of scope:** Phase 83 (`FAIL/18,31,65` + retry card + auto-trash) — bot code, separate phase; only annotate it as "видим в проде, ждёт фазы 83" in `system/sip-cause-codes.md`. `potential` migration to Skills, cleanup of the 3 dirty `potential` specs, any bot code, webapp internals.

---

## File Structure

**Scripts / tests (the executable contract):**
- `scripts/setup_qa_assistant.sh` — REWRITE: generic skills loop for `SKILL_PROJECTS=(call)` + `specs-index` generation + `allow:["Skill"]`; `potential` → rules block unchanged.
- `tests/libs/scripts/test_setup_qa_assistant.py` — REWRITE: keep potential/rules/CLAUDE.md/idempotency/deny locks; add skill-generation, specs-index, allow, no-system-leak-into-skills, single-file-per-skill locks.
- `tests/libs/docs/test_docs_flat_clean.py` — EXTEND: add a `call`-only frontmatter lock (`name == call-<basename>`, non-empty `description`).

**Manager specs (flat `docs/call/`, each = a `SKILL.md`; frontmatter `name: call-<basename>`):**
- `obzvon-guide.md` (NEW, no system twin) — overview, daily cycle, two-message UX, what `/start` does at the top level.
- `telephony.md` (NEW) — how a call physically happens (softphone, line, online status) + the SIP error surfaces and how to fix them.
- `batch-list.md` (NEW) — the call list + `/start`.
- `calling.md` (NEW) — the contact card across its on-screen states + call results.
- `refresh.md` (NEW) — the `🔄 Обновить` button outcomes.
- `disposition.md` (NEW) — post-call buttons + each contact's fate.
- `tabs.md` (NEW) — tab switching + lock/colour rules.
- `add-contact.md` (REWRITE the existing flat file) — `➕` phone check (3 ownership outcomes) + creation.
- `phones.md` (NEW) — the phone block on the card.

**System twins (`docs/call/system/`):**
- NEW: `telephony.md`, `batch-list.md`, `calling.md`, `refresh.md`, `disposition.md`, `tabs.md`, `add-contact.md`, `batch-distribution.md` (engine-only), `db-schema.md` (engine-only).
- REWRITE: `redis-keys.md` (drop `onboarding_step`, document `answered`/`active_tab`, `reset_keep_cursor`).
- UPDATE: `contact-phones.md` (phones twin; migration 011 index; trash append-only), `sip-cause-codes.md` (annotate `FAIL/18,31,65` → phase 83; confirm `dead_number` level), `rules.md` (drop Telethon/onboarding references; fix `reset_keep_cursor`).
- VERIFY (no change expected): `error-reporting.md`, `i18n-mapping.md`, `log-module-tag.md`.
- DELETE: `call-log.md` (table does not exist).

**Deletions:**
- `docs/call/trainee/` — all 11 files, after content is extracted.

**Assistant brain:**
- `docs/qa/system/assistant-claude.md` — REWRITE: covers Обзвон (Skills mechanics: consult `specs-index` first → open the topic skill → answer strictly from it) + Потенциальные (rules, already loaded); boundaries unchanged.

---

## Task order rationale

TDD-honest, dependency-correct: infra first (self-contained, testable against the current single flat file), then the frontmatter lock goes **RED**, then specs make it **GREEN** one at a time (each new spec is auto-covered by the generic setup test and must keep the frontmatter lock green), then system-only docs (never copied/scanned), then deletions, then the assistant brain, then a final 100%-vs-code re-review.

---

## Task 1: Rewrite `setup_qa_assistant.sh` (generic skills + specs-index + allow)

**Files:**
- Modify: `scripts/setup_qa_assistant.sh`

- [ ] **Step 1: Replace the whole script with the generic version**

```bash
#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
QA_DIR="$PROJECT_ROOT/qa-assistant"

# Projects whose flat manager specs ship as Claude Code Skills (progressive
# disclosure: only the skill DESCRIPTIONS load at session start; a spec body
# loads only when its topic is asked). Add a project here once its flat specs
# carry skill frontmatter — one word, zero other edits.
SKILL_PROJECTS=(call)

echo "Setting up qa-assistant project (refreshing specs)..."
mkdir -p "$QA_DIR/.claude"

# Own git repo so Claude Code reads THIS CLAUDE.md, not the parent's.
# Idempotent: init only when absent so re-runs (every deploy build) are safe.
[ -d "$QA_DIR/.git" ] || git init "$QA_DIR" --quiet

# --- Rules: potential stays on the legacy eager-load mechanism (a byte-for-byte
# copy of docs/potential/*.md, auto-loaded at session start). Migrates to Skills
# in a later phase. Wipe first so removed upstream specs drop out. The glob is
# NON-RECURSIVE, so docs/potential/system/** never reaches the assistant. ---
rm -rf "$QA_DIR/.claude/rules"
mkdir -p "$QA_DIR/.claude/rules"
for f in "$PROJECT_ROOT"/docs/potential/*.md; do
    [ -f "$f" ] || continue
    cp "$f" "$QA_DIR/.claude/rules/$(basename "$f")"
done

# --- Skills: each flat manager spec of every SKILL_PROJECTS project becomes a
# self-contained <proj>-<basename>/SKILL.md (folder prefix avoids cross-project
# name collisions). The NON-RECURSIVE glob never reaches docs/<proj>/system/**,
# so technical twins stay invisible. Wipe+rebuild keeps the run idempotent. ---
rm -rf "$QA_DIR/.claude/skills"
mkdir -p "$QA_DIR/.claude/skills"

# specs-index: a table-of-contents skill the assistant consults FIRST to find
# which topic skill to open. Auto-assembled from each spec's name + H1 title.
INDEX_DIR="$QA_DIR/.claude/skills/specs-index"
mkdir -p "$INDEX_DIR"
{
    echo "---"
    echo "name: specs-index"
    echo "description: Start here for any обзвон question. This is the table of contents of all обзвон topics — read it first to find which topic skill to open, then open that skill by name."
    echo "---"
    echo
    echo "# Обзвон — topic index"
    echo
    echo "Find the topic below, then open its skill by name and answer strictly from it."
    echo
} > "$INDEX_DIR/SKILL.md"

for proj in "${SKILL_PROJECTS[@]}"; do
    for f in "$PROJECT_ROOT"/docs/"$proj"/*.md; do
        [ -f "$f" ] || continue
        base="$(basename "$f" .md)"
        skill="$proj-$base"
        skill_dir="$QA_DIR/.claude/skills/$skill"
        mkdir -p "$skill_dir"
        cp "$f" "$skill_dir/SKILL.md"
        title="$(grep -m1 '^# ' "$f" | sed 's/^# //')"
        echo "- **$skill** — $title" >> "$INDEX_DIR/SKILL.md"
    done
done

# CLAUDE.md is the assistant's system prompt — the qa feature's brain, not a
# manager spec. It lives under docs/qa/system/, which the NON-RECURSIVE rules
# glob never reaches, so it is never copied as a rule.
cp "$PROJECT_ROOT/docs/qa/system/assistant-claude.md" "$QA_DIR/CLAUDE.md"

# Read-only Q&A sandbox: deny everything that reads or mutates the filesystem,
# allow only the Skill tool (the assistant invokes a topic skill to load its
# body; the Skill tool loads content directly, so Read can stay denied).
cat > "$QA_DIR/.claude/settings.json" << 'SETTINGS'
{
  "permissions": {
    "deny": ["Edit", "Write", "Bash", "NotebookEdit", "Read"],
    "allow": ["Skill"]
  }
}
SETTINGS

echo "Done. qa-assistant/ specs refreshed at $QA_DIR"
```

- [ ] **Step 2: Smoke-run the script against the live repo**

Run: `bash scripts/setup_qa_assistant.sh && ls qa-assistant/.claude/skills/ && cat qa-assistant/.claude/settings.json`
Expected: `Done. qa-assistant/ ...`; `skills/` contains `call-add-contact/` and `specs-index/` (only `add-contact.md` is flat right now); `settings.json` shows both `deny` and `allow:["Skill"]`.
Then clean the working-tree artifact (it is git-ignored / rebuilt on deploy): `rm -rf qa-assistant`

- [ ] **Step 3: Commit**

```bash
git add scripts/setup_qa_assistant.sh
git commit -m "$(cat <<'EOF'
refactor(qa): generic skills generator for call (+ specs-index, allow Skill)

potential stays on the rules mechanism byte-for-byte; call flat specs now
become qa-assistant/.claude/skills/call-<x>/SKILL.md with a specs-index TOC.

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
EOF
)"
```

---

## Task 2: Rewrite the setup drift-lock test

**Files:**
- Modify: `tests/libs/scripts/test_setup_qa_assistant.py`

- [ ] **Step 1: Replace the whole test file**

```python
"""Lock setup_qa_assistant.sh output (Phase: call-skills-rewrite).

Runs the REAL script inside a throwaway copy of scripts/ + docs/ so PROJECT_ROOT
resolves to tmp_path and nothing in the repo is touched. potential ships as
eager-loaded rules; call ships as Claude Code Skills (one SKILL.md per flat
manager spec) plus a generated specs-index. These are SYNC tests — the script is
a subprocess, no asyncio involved.
"""

import json
import shutil
import subprocess
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]  # tests/libs/scripts/ -> repo root

# The assistant is a READ-ONLY Q&A surface; this deny-list is its only sandbox.
# Dropping any entry (esp. Bash/Read) would silently let it execute or read.
_EXPECTED_DENY = {"Edit", "Write", "Bash", "NotebookEdit", "Read"}


def _run_in_sandbox(tmp_path: Path) -> Path:
    shutil.copytree(_ROOT / "scripts", tmp_path / "scripts")
    shutil.copytree(_ROOT / "docs", tmp_path / "docs")
    result = subprocess.run(
        ["bash", str(tmp_path / "scripts" / "setup_qa_assistant.sh")],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (
        f"script failed:\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    )
    return tmp_path / "qa-assistant"


def _flat_call_specs(tmp_path: Path) -> set[str]:
    return {p.stem for p in (tmp_path / "docs" / "call").glob("*.md")}


def _skill_dirs(qa: Path) -> set[str]:
    return {p.name for p in (qa / ".claude" / "skills").iterdir() if p.is_dir()}


def test_claude_md_built_from_assistant_prompt(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    built = (qa / "CLAUDE.md").read_text(encoding="utf-8")
    source = (tmp_path / "docs" / "qa" / "system" / "assistant-claude.md").read_text(
        encoding="utf-8"
    )
    assert built == source


def test_rules_equal_flat_potential_specs(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    rules = {p.name for p in (qa / ".claude" / "rules").glob("*.md")}
    flat = {p.name for p in (tmp_path / "docs" / "potential").glob("*.md")}
    assert rules == flat, f"rules != flat potential specs; diff={rules ^ flat}"


def test_call_flat_specs_become_skills_verbatim(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    for stem in _flat_call_specs(tmp_path):
        skill = qa / ".claude" / "skills" / f"call-{stem}" / "SKILL.md"
        assert skill.is_file(), f"missing skill for call-{stem}"
        flat = (tmp_path / "docs" / "call" / f"{stem}.md").read_text(encoding="utf-8")
        assert skill.read_text(encoding="utf-8") == flat, (
            f"call-{stem}/SKILL.md is not a verbatim copy of the flat spec"
        )


def test_skill_dirs_are_exactly_call_specs_plus_index(tmp_path: Path) -> None:
    # Set equality is the leak guard: any file from docs/**/system/** turned into
    # a skill, or any missing/extra skill, breaks this. specs-index is the only
    # non-spec skill.
    qa = _run_in_sandbox(tmp_path)
    expected = {f"call-{stem}" for stem in _flat_call_specs(tmp_path)} | {"specs-index"}
    assert _skill_dirs(qa) == expected, f"skill dirs drifted: {_skill_dirs(qa) ^ expected}"


def test_no_system_file_leaks_into_skills(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    skills = _skill_dirs(qa)
    # A system/-only basename must never become a skill folder.
    system_only_stems = {
        p.stem
        for p in (tmp_path / "docs").glob("**/system/**/*.md")
        if p.stem not in _flat_call_specs(tmp_path)
    }
    leaked = {s for s in skills if s.removeprefix("call-") in system_only_stems}
    assert not leaked, f"system/-only files leaked into skills: {leaked}"
    # Belt-and-braces: known engine-only / deleted names must not appear.
    for forbidden in ("call-db-schema", "call-batch-distribution", "call-call-log"):
        assert forbidden not in skills


def test_each_skill_is_single_self_contained_file(tmp_path: Path) -> None:
    # ≤500-line, no-bundled-sub-files rule: the read-only assistant cannot Read,
    # so a skill must be exactly one SKILL.md with no sibling files.
    qa = _run_in_sandbox(tmp_path)
    for d in (qa / ".claude" / "skills").iterdir():
        if not d.is_dir():
            continue
        files = sorted(p.name for p in d.iterdir())
        assert files == ["SKILL.md"], f"{d.name} is not a single SKILL.md: {files}"


def test_specs_index_lists_every_call_skill(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    index = qa / ".claude" / "skills" / "specs-index" / "SKILL.md"
    assert index.is_file(), "specs-index skill missing"
    body = index.read_text(encoding="utf-8")
    assert body.startswith("---\nname: specs-index\n"), "specs-index needs frontmatter"
    for stem in _flat_call_specs(tmp_path):
        assert f"call-{stem}" in body, f"specs-index does not list call-{stem}"


def test_no_system_file_leaks_into_rules(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    rules = {p.name for p in (qa / ".claude" / "rules").glob("*.md")}
    system_names = {p.name for p in (tmp_path / "docs").glob("**/system/**/*.md")}
    flat_potential = {p.name for p in (tmp_path / "docs" / "potential").glob("*.md")}
    system_only = system_names - flat_potential
    leaked = rules & system_only
    assert not leaked, f"system/-only files leaked into assistant rules: {leaked}"
    for forbidden in ("db-schema.md", "logging-events.md", "qa-claude.md"):
        assert forbidden not in rules
    assert not any(n.startswith("potential-normalizer-") for n in rules)


def test_settings_deny_list_locks_assistant_read_only(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    settings = json.loads((qa / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert set(settings["permissions"]["deny"]) == _EXPECTED_DENY, (
        f"assistant sandbox deny-list drifted: {settings['permissions']['deny']}"
    )


def test_settings_allows_only_the_skill_tool(tmp_path: Path) -> None:
    # Skills are useless if the assistant cannot invoke them; an over-broad allow
    # would breach the read-only sandbox. Lock the allow-list to exactly Skill.
    qa = _run_in_sandbox(tmp_path)
    settings = json.loads((qa / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert settings["permissions"]["allow"] == ["Skill"], (
        f"assistant allow-list drifted: {settings['permissions'].get('allow')}"
    )


def test_rerun_is_idempotent(tmp_path: Path) -> None:
    # The script runs on EVERY deploy build; a second run must reproduce the same
    # CLAUDE.md + rules + skills, not fail (git-init guard) or accumulate cruft.
    qa = _run_in_sandbox(tmp_path)
    first_claude = (qa / "CLAUDE.md").read_text(encoding="utf-8")
    first_rules = {p.name for p in (qa / ".claude" / "rules").glob("*.md")}
    first_skills = _skill_dirs(qa)
    first_index = (qa / ".claude" / "skills" / "specs-index" / "SKILL.md").read_text(
        encoding="utf-8"
    )
    rerun = subprocess.run(
        ["bash", str(tmp_path / "scripts" / "setup_qa_assistant.sh")],
        capture_output=True,
        text=True,
    )
    assert rerun.returncode == 0, (
        f"re-run failed:\nSTDOUT:\n{rerun.stdout}\nSTDERR:\n{rerun.stderr}"
    )
    assert (qa / "CLAUDE.md").read_text(encoding="utf-8") == first_claude
    assert {p.name for p in (qa / ".claude" / "rules").glob("*.md")} == first_rules
    assert _skill_dirs(qa) == first_skills
    assert (
        qa / ".claude" / "skills" / "specs-index" / "SKILL.md"
    ).read_text(encoding="utf-8") == first_index
```

- [ ] **Step 2: Run the setup test**

Run: `python -m pytest tests/libs/scripts/test_setup_qa_assistant.py -q`
Expected: all PASS. The repo currently has one flat call spec (`add-contact.md`), so the skill / index / leak / single-file / idempotency locks all hold with the generic script.

- [ ] **Step 3: Commit**

```bash
git add tests/libs/scripts/test_setup_qa_assistant.py
git commit -m "$(cat <<'EOF'
test(qa): lock skills generation, specs-index, allow:[Skill], no system leak

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
EOF
)"
```

---

## Task 3: Add the call frontmatter lock to `test_docs_flat_clean.py` (RED)

**Files:**
- Modify: `tests/libs/docs/test_docs_flat_clean.py`

- [ ] **Step 1: Append the frontmatter-lock test (keep everything else unchanged)**

Add these two module-level constants near the existing regexes:

```python
# A flat call spec IS a Claude Code SKILL.md, so it MUST carry valid skill
# frontmatter. Scoped to call only — potential flat specs are eager rules with
# no frontmatter and migrate to Skills in a later phase.
_FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
```

Append this test function:

```python
def test_call_flat_specs_have_skill_frontmatter() -> None:
    call_dir = _DOCS / "call"
    if not call_dir.is_dir():
        return
    for f in sorted(call_dir.glob("*.md")):
        text = f.read_text(encoding="utf-8")
        m = _FRONTMATTER.match(text)
        assert m, f"{f.name}: missing YAML frontmatter (a SKILL.md needs it)"
        fm = m.group(1)
        name = re.search(r"^name:\s*(\S+)\s*$", fm, re.MULTILINE)
        assert name, f"{f.name}: frontmatter missing 'name'"
        assert name.group(1) == f"call-{f.stem}", (
            f"{f.name}: name must be 'call-{f.stem}', got '{name.group(1)}'"
        )
        desc = re.search(r"^description:\s*(.+\S)\s*$", fm, re.MULTILINE)
        assert desc, f"{f.name}: frontmatter missing a non-empty 'description'"
```

- [ ] **Step 2: Run it — expect RED**

Run: `python -m pytest tests/libs/docs/test_docs_flat_clean.py::test_call_flat_specs_have_skill_frontmatter -q`
Expected: FAIL — `add-contact.md: missing YAML frontmatter` (the only flat call spec has none yet). This RED is what Task 4 turns green.

- [ ] **Step 3: Commit**

```bash
git add tests/libs/docs/test_docs_flat_clean.py
git commit -m "$(cat <<'EOF'
test(docs): lock call flat specs to skill frontmatter (name + description)

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
EOF
)"
```

---

## Task 4: Rewrite `add-contact` manager spec (+frontmatter, 3rd outcome) + system twin

**Files:**
- Modify: `docs/call/add-contact.md`
- Create: `docs/call/system/add-contact.md`

**Source:** existing flat `docs/call/add-contact.md` + `docs/call/trainee/add-contact.md` + design §4.7. Verified bot strings (grepped from `call_bot/features/trainee/templates/batch_list.py`):

| Surface | RU | UZ |
|---|---|---|
| prompt | `📱 Введите номер телефона` | `📱 Telefon raqamini kiriting` |
| no `+` | `⚠️ Номер должен начинаться с +` | `⚠️ Raqam + bilan boshlanishi kerak` |
| non-digits | `⚠️ После + только цифры` | `⚠️ + dan keyin faqat raqamlar` |
| length | `⚠️ Номер от 10 до 15 цифр` | `⚠️ Raqam 10 dan 15 gacha raqam` |
| not real | `⚠️ Номер не существует для этой страны` | `⚠️ Bu mamlakat uchun raqam mavjud emas` |
| taken (other) | `⚠️ Закреплён за {имя}` | `⚠️ {имя} ga biriktirilgan` |
| already yours | `✅ Она уже в твоём списке` | `✅ U allaqachon sizning ro'yxatingizda` |
| free | `✅ Номер свободен` | `✅ Raqam bo'sh` |
| cancel button | `◀ Отмена` | `◀ Bekor qilish` |
| create button | `➕ Создать анкету` | `➕ Anketa yaratish` |
| add button | `➕ Добавить анкету` | `➕ Anketa qo'shish` |

- [ ] **Step 1: Write the manager spec** `docs/call/add-contact.md`

Begin with EXACTLY this frontmatter + banner, then the body:

```markdown
---
name: call-add-contact
description: Use when the manager asks about adding a new woman by hand from the call list — the plus button, typing a phone number, the format checks, the three ownership results (already yours, taken by another, free), and creating her card.
---

# Add a contact by hand — ➕ Добавить анкету

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.
```

Body sections (English prose, verbatim RU/UZ tables, bare ``` mock-ups). Cover, drawing on the design §4.7 and the table above:
1. **Where it starts** — `[➕ Добавить анкету]` / `[➕ Anketa qo'shish]` (blue) at the bottom of the call list; pressing it edits the working message to the phone prompt with a `[◀ Отмена]` row; the 💎 and ❓ tabs turn red (point to `call-tabs`).
2. **Typing the number** — the manager types a phone in chat; format is checked first; on a bad format the bot replies with the matching ⚠️ message, then BOTH the manager's message and the error reply disappear after a few seconds while the prompt stays, so she retries on a clean screen. Show the 4-row format table. Valid example `+998901234567`; invalid: no `+`, spaces, too short.
3. **Ownership check — THREE results** (this is the corrected count — the old flat spec knew only two): the table of free / already-yours / taken-by-another, each with its message and its buttons (`[◀ Отмена]` alone for taken & already-yours; `[◀ Отмена] [➕ Создать анкету]` for free). `[➕ Создать анкету]` opens the Mini App with the phone pre-filled.
4. **Creating in the Mini App** — minimum name + one phone; name 3–100 chars, Cyrillic OR Latin (not mixed), at most 3 words, saved with each word capitalised; 1–5 phones, exactly one main number, and the main number must be Uzbek (starts +998) or saving is refused. The free-number screen only checks the *format*, so a non-Uzbek number passes that screen but is refused at save.
5. **After saving** — the window closes, the 💎/❓ tabs turn blue again, the call list redraws; the new woman is NOT in the current batch — she appears at the next `🔄 Новый список` and goes straight into Потенциальные.
6. **Cancel / one message** — `[◀ Отмена]` on any screen returns to the list; everything happens by editing one message (only the typed phone message is created then deleted).

- [ ] **Step 2: Write the system twin** `docs/call/system/add-contact.md`

Plain technical reference (no frontmatter needed; `system/` is never scanned/copied). Draw from `docs/call/trainee/add-contact.md` + the existing flat spec's §4 + grep. Document:
- Entry: `➕` button = `WebAppInfo(url="{webapp_url}?mode=create")` on the batch keyboard; phone-check flow edits the main message (`batch.py` add-contact handlers).
- Format validation order + the four template methods in `templates/batch_list.py`; transient-reply autodelete via `schedule_delete` (3s).
- Ownership check service path (`status`/`assigned_to` lookup), the three branches, and which template each uses.
- Creation endpoint `POST /api/webapp/contact` — auth `tma`, `ContactCreateRequest`, `status=assigned`, `assigned_to=telegram_id`, `disposition=manually_added`, name `str.title()`, 1–5 phones with one `is_primary`, `primary_must_be_uz` enforced in `_validate_phones`. Returns `{ "contact_id": N }`.
- Note Google Sheets removed (S1a) — no post-create side effect.

- [ ] **Step 3: Run both doc tests + the setup test**

Run: `python -m pytest tests/libs/docs/test_docs_flat_clean.py tests/libs/scripts/test_setup_qa_assistant.py -q`
Expected: all PASS — the frontmatter lock is now GREEN (add-contact has frontmatter), the no-technical scan passes (clean prose), and the setup test still generates `call-add-contact`.
If the scan flags a hit, fix the offending token (see "Manager-spec cleanliness" constraints) and re-run.

- [ ] **Step 4: Commit**

```bash
git add docs/call/add-contact.md docs/call/system/add-contact.md
git commit -m "$(cat <<'EOF'
docs(call): add-contact manager skill + system twin (3 ownership outcomes)

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
EOF
)"
```

---

## Task 5: `obzvon-guide` manager spec (overview, no system twin)

**Files:**
- Create: `docs/call/obzvon-guide.md`

**Source:** design §4.1 + the exemplar `docs/potential/pipeline-guide.md`. Verified anchor text (`call_bot/services/main_message_service.py`): RU `☰\n📞 Обзвон\n💎 Потенциальные анкеты\n❓ Помощник`, UZ `☰\n📞 Qo'ng'iroqlar\n💎 Potensial anketalar\n❓ Yordamchi`. Tab row `[📞][💎][❓]`.

- [ ] **Step 1: Write the spec**

Frontmatter + banner, then body:

```markdown
---
name: call-obzvon-guide
description: Use for the big picture of обзвон — what it is, the daily cycle of calling assigned women, the two on-screen messages (the pinned tab anchor and the working message), and what /start does. Start here when the question is general rather than about one specific button or screen.
---

# Обзвон — guide

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.
```

Body (English prose):
- **What обзвон is** — the trainee receives a batch of up to 10 women to call; she calls each, hears the result, picks what happened, and the contact moves on (to Потенциальные, back to the queue on a timer, or to the trash).
- **Two messages on screen** — a pinned **anchor** message showing the three-line menu (quote both RU/UZ anchor texts) with the tab row `[📞][💎][❓]` (tabs live on the anchor — point to `call-tabs`); and a separate **working** message that shows the list or a card. The working message is edited in place; the anchor stays put.
- **The daily cycle** — open the list → press a number → the card opens → 📞 → wait → see the result → pick a status → back to the list → next; when all 10 are done, `🔄 Новый список` brings the next 10.
- **What `/start` does** — wipes the old messages, settles already-called contacts, keeps the rest assigned to her, and drops a fresh anchor + list at the bottom of the chat; the path is the same for a brand-new trainee and a returning one (point to `call-batch-list` for detail).
- **Where to read more** — one line each pointing to `call-telephony`, `call-batch-list`, `call-calling`, `call-disposition`, `call-add-contact`, `call-tabs`, `call-phones`, `call-refresh`.

- [ ] **Step 2: Run doc + setup tests**

Run: `python -m pytest tests/libs/docs/test_docs_flat_clean.py tests/libs/scripts/test_setup_qa_assistant.py -q`
Expected: PASS (clean prose, frontmatter present, `call-obzvon-guide` skill generated).

- [ ] **Step 3: Commit**

```bash
git add docs/call/obzvon-guide.md
git commit -m "$(cat <<'EOF'
docs(call): obzvon-guide overview skill

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
EOF
)"
```

---

## Task 6: `telephony` manager spec + system twin

**Files:**
- Create: `docs/call/telephony.md`
- Create: `docs/call/system/telephony.md`

**Source:** design §4.2 + `docs/call/trainee/call-refresh.md` + `docs/call/trainee/contact-funnel.md` (operator voice messages table) + verified strings (`contact_card.py`): SIP-not-found RU `🛑 Ваш SIP номер не работает` / UZ `🛑 Sizning SIP raqamingiz ishlamayapti`; line-not-online RU `🛑 Линия не в сети — проверьте, что в софтфоне выбрана ваша линия и стоит статус «В сети»`; telephony-down RU `⚠️ Проблемы с телефонией, попробуйте через полчаса`. Manager fields (`libs/models/manager.py`): `sip_line`, `unitalk_login`, `unitalk_password`. Call API: `direct_call(sip, number, meta)` → `phones/directCall` (`unitalk_service.py`).

- [ ] **Step 1: Write the manager spec** `docs/call/telephony.md`

Frontmatter:
```markdown
---
name: call-telephony
description: Use when the manager asks how a call physically goes out, what a softphone or line is, why she must be online to call, or what the line errors mean — your SIP number does not work, the line is not online, problems with telephony — and how to fix them.
---
```
Banner + body (English prose, quote bot messages verbatim):
- **How a call goes out** — each trainee has her own phone **line** in the calling system, with her own login and password. Calls go through a **softphone** (the dialer in the browser): she must open it, sign in to her line, and set status «В сети» / online — otherwise nothing dials. Pressing 📞 rings from *her* line to the contact's number; she hears the ringing in her headset.
- **Line errors and how to fix them** — a table: `🛑 Ваш SIP номер не работает` (her line is missing/not found → tell the manager who set up lines), `🛑 Линия не в сети — проверьте, что в софтфоне выбрана ваша линия и стоит статус «В сети»` (open the softphone, pick her line, set online), `⚠️ Проблемы с телефонией, попробуйте через полчаса` (the calling system is down → wait). Each row RU + UZ + plain "what to do".
- **"The call got lost"** — if the status is not online or the softphone is not registered, a call can ring then vanish; fix = re-check the softphone status (point to `call-refresh` for the 🔄 recovery).
- **Operator voice prompts cheat-sheet** — the 9-row "what she hears → what it means" table from `contact-funnel`, since she classifies the call by ear (point to `call-disposition` for which button to press). Keep it plain.
- Note: the call-result texts (✅/📵/☎️…) live in `call-calling`.

- [ ] **Step 2: Write the system twin** `docs/call/system/telephony.md`

Document: each trainee = a Unitalk **operator** with `sip_line` + `unitalk_login` + `unitalk_password` on the `Manager` model; `CallService.call()` reads `sip_line` and calls `UnitalkServiceInitiator.direct_call(sip=, number=, meta=)` → `POST {api_url}/phones/directCall`; mapping of Unitalk rejections to domain `CallError` (SIP_NOT_FOUND / SIP_BUSY / API_DOWN) and the card templates that render each (`contact_card.py`). History-API recovery → cross-link `system/refresh.md`. Result codes (Q.850) → cross-link `system/sip-cause-codes.md`. List files: `services/call_service.py`, `services/unitalk_service.py`, `services/protocols.py` (`CallInitiator`, `CallHistoryReader`), `providers/unitalk.py`, `errors.py` (`CallError`).

- [ ] **Step 3: Run tests**

Run: `python -m pytest tests/libs/docs/test_docs_flat_clean.py tests/libs/scripts/test_setup_qa_assistant.py -q`
Expected: PASS. Watch for scanner hits on `directCall`/dotted idents in the *manager* file — those belong only in the system twin.

- [ ] **Step 4: Commit**

```bash
git add docs/call/telephony.md docs/call/system/telephony.md
git commit -m "$(cat <<'EOF'
docs(call): telephony manager skill + system twin (softphone, line, SIP errors)

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
EOF
)"
```

---

## Task 7: `batch-list` manager spec + system twin

**Files:**
- Create: `docs/call/batch-list.md`
- Create: `docs/call/system/batch-list.md`

**Source:** design §4.3 + `docs/call/trainee/batch-list.md` + `docs/call/trainee/batch-distribution.md` (for `/start`). Verified strings (`templates/batch_list.py`): header RU `📋 Контакты для обзвона ({processed}/{count} обработано):` (find UZ in the file — it is the multi-line `Qo'ng'iroq uchun kontaktlar (...)` form); exhausted toast RU `✅ Нет контактов для обзвона. Все контакты обработаны!`; empty RU `📋 Контакты для обзвона\n\nСвободных контактов нет` / UZ `📋 Qo'ng'iroq uchun kontaktlar\n\nBo'sh kontaktlar yo'q`; buttons `🔄 Обновить`/`🔄 Yangilash`, `🔄 Новый список`/`🔄 Yangi ro'yxat`, `➕ Добавить анкету`/`➕ Anketa qo'shish`. Custom-emoji fresh-ad-lead badge: `libs/telegram/custom_emoji.py` id `5195402379243071510`, shown for `is_ad_source(source) and ad_first_called_at is None`.

- [ ] **Step 1: Write the manager spec** `docs/call/batch-list.md`

Frontmatter:
```markdown
---
name: call-batch-list
description: Use when the manager asks about the call list itself — the header count, the numbered contact buttons and their colours, what counts as processed, the new-list button, the empty list, the refresh button, and what /start rebuilds.
---
```
Banner + body (open the UZ header/exhausted strings from `templates/batch_list.py` and paste them verbatim):
1. **The list screen** — header `📋 Контакты для обзвона ({processed}/{count} обработано):` (+ UZ), up to 10 numbered buttons, 5 per row; a fresh advertising lead shows as a custom badge with no number.
2. **Button colours** — blue = not called / call in progress / system error (no-money, all-lines-busy); green = got through; red = not reached or bad number. (Cross-link `call-calling`/`call-disposition` for which result maps to which colour.)
3. **What "processed" means** — there is a result (except no-money / all-lines-busy) OR the number was bad.
4. **`🔄 Новый список` / `🔄 Yangi ro'yxat`** — appears only when ALL 10 are processed; when the base is exhausted the toast `✅ Нет контактов для обзвона. Все контакты обработаны!` (+ UZ) shows. `➕ Добавить анкету` is blue and present whenever adding is enabled (point to `call-add-contact`).
5. **Empty list** — quote the empty message + `[🔄 Обновить]` / `[🔄 Yangilash]`.
6. **What `/start` does** — deletes old messages, settles called contacts, keeps the rest assigned, drops a fresh anchor + list at the bottom; same for new and returning trainees; `/start` and `🔄 Обновить` always reset to a clean view.

- [ ] **Step 2: Write the system twin** `docs/call/system/batch-list.md`

Document: render path (`render_batch.py`: `render_batch_list`, `format_batch_text`, `build_batch_keyboard`, `contact_button_style`, `_is_processed`), templates (`templates/batch_list.py`), the colour/processed rules table (cross-link `system/sip-cause-codes.md`), the custom-emoji badge (`render_batch.py:108` `icon_custom_emoji_id=TELEGRAM_EMOJI_ID`, fresh-ad-lead condition in `batch_service.py`), `🔄 Новый список` server guard (`on_new_batch` `new_batch_blocked`), and `/start` orchestration (cross-link `system/batch-distribution.md`). List files: `features/trainee/handlers/batch.py`, `handlers/start.py`, `render_batch.py`, `templates/batch_list.py`, `services/batch_service.py`, `repositories/redis_session.py`, `repositories/redis_call_state.py`.

- [ ] **Step 3: Run tests**

Run: `python -m pytest tests/libs/docs/test_docs_flat_clean.py tests/libs/scripts/test_setup_qa_assistant.py -q`
Expected: PASS.

- [ ] **Step 4: Commit**

```bash
git add docs/call/batch-list.md docs/call/system/batch-list.md
git commit -m "$(cat <<'EOF'
docs(call): batch-list manager skill + system twin

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
EOF
)"
```

---

## Task 8: `calling` manager spec + system twin

**Files:**
- Create: `docs/call/calling.md`
- Create: `docs/call/system/calling.md`

**Source:** design §4.4 + `docs/call/trainee/call.md` + `system/sip-cause-codes.md`. Verified strings: card heading `📋 Карточка контакта` / `📋 Kontakt kartasi`; call button `📞 Позвонить` / `📞 Qo'ng'iroq qilish`; calling `📞 Звонок идёт... Ожидайте ответа`; result section headers `<b>Результат звонка:</b>` / `<b>Qo'ng'iroq natijasi:</b>`; chosen-status header `<b>Ваш выбор:</b>` (verify exact wording in `contact_card.py`); the (state,cause) result table from design §4.4 / `system/sip-cause-codes.md` (verbatim). Before-call errors from `contact_card.py` (SIP texts as in Task 6) + `⚠️ Номер неверный, обзванивайте следующих`.

- [ ] **Step 1: Write the manager spec** `docs/call/calling.md`

Frontmatter:
```markdown
---
name: call-calling
description: Use when the manager asks about the contact card and what each call result means — the card before a call, during a call, after the person answers, the result messages (got through, no answer, busy, call dropped, number does not exist, no money, all lines busy), the errors shown before a call, and when the call and edit buttons appear.
---
```
Banner + body. Describe the card by what the manager SEES, grouped as plain screens (NOT internal state names):
1. **Before a call** — heading + phone block (point to `call-phones`) + fields (name, city, age, height, weight, children, caesarean, blood — each only if filled), buttons `[📞 Позвонить]` `[◀️ К списку]`.
2. **During a call** — `📞 Звонок идёт... Ожидайте ответа` with `[🔄 Обновить]` (point to `call-refresh`); once the person picks up, `[✏️ Изменить]` appears next to it (opens the Mini App).
3. **After the call — results** — the full (state,cause) table verbatim: RU + UZ text, whether 📞 returns, button colour, counted-as-called. Include: got through `✅ Дозвонилась ({sec} сек)`; `📵 Не берёт трубку или недоступен`; `☎️ Занято`; `💔 Звонок оборвался`; `❌ Номер не существует или не обслуживается`; `🛑 Деньги закончились, пополните баланс` (blue, not processed, 📞 stays); `⚠️ Все линии заняты, попробуйте позже` (blue, not processed); fallback `⚠️ Неизвестная ошибка, попробуйте ещё раз`.
4. **Errors shown before the call even starts** — the SIP / line / telephony messages + `⚠️ Номер неверный, обзванивайте следующих` (wrong number → only `[◀️ К списку]`, the contact goes to trash; others keep 📞 to retry). Cross-link `call-telephony`.
5. **After choosing a status** — the card shows `<b>Результат звонка:</b>` then `<b>Ваш выбор:</b>` (verify wording); 📞 returns only for "не поговорили / ничего не слышно / гудки не берёт / занято" (cross-link `call-disposition`). `✏️ Изменить` shows when the person answered and editing is enabled, except for trash statuses.
6. **"Была в архиве" block** — quote `🗑 Ранее была в архиве` / `🗑 Ранее была в архиве (N раз)` (+ UZ `🗑 Avval arxivda bo‘lgan`) with an expandable date+reason block.
7. Note all card popups are top-strip toasts (no OK button).

- [ ] **Step 2: Write the system twin** `docs/call/system/calling.md`

Document: card-state precedence in `render_card.py` → `format_card_text()` (DONE → ERROR → CALLING → CALLING+ANSWERED → INITIAL), button matrix (`_NO_CALL_COMBOS`, `_show_call_after_result`, `show_edit=call_state.answered`), `📞`-after-disposition whitelist `_CALL_AFTER_DISPOSITIONS` {`not_talked`,`no_audio`,`no_answer`,`busy`}, the call flow (`on_call` → `on_call_impl` → Unitalk), webhook `CALL_END`/`CALL_ANSWER` paths (`api/routes/unitalk.py`, `call_answer.py`), `mark_called` skip for NOMONEY/BUSYOUT/SIP, WRONG_PHONE → `move_to_trash` (`dead_number`, `trashed_by=0`), Mini App `✏️` `WebAppInfo(url="{webapp_url}/?contact_id={id}")`, re-render safety. Cross-link `system/sip-cause-codes.md`, `system/refresh.md`, `system/disposition.md`, `system/telephony.md`. List files from `trainee/call.md`'s file table.

- [ ] **Step 3: Run tests** — `python -m pytest tests/libs/docs/test_docs_flat_clean.py tests/libs/scripts/test_setup_qa_assistant.py -q` → PASS.

- [ ] **Step 4: Commit**

```bash
git add docs/call/calling.md docs/call/system/calling.md
git commit -m "$(cat <<'EOF'
docs(call): calling manager skill + system twin (card states + results)

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
EOF
)"
```

---

## Task 9: `refresh` manager spec + system twin

**Files:**
- Create: `docs/call/refresh.md`
- Create: `docs/call/system/refresh.md`

**Source:** design §4.5 + `docs/call/trainee/call-refresh.md`. Verified strings (`templates/contact_card.py`): too-early `📞 Подождите, звонок ещё идёт`; still-calling `📞 Звонок ещё идёт`; api-error `⚠️ Ошибка на стороне телефонии, попробуйте через минуту` (find each `btn_refresh`/`refresh_*` method's UZ in the file). Note the design says "<5 сек" for the too-early toast and the trainee source says "15 сек" timeout — reconcile against `card.py`/`call_service.py` and use the code value.

- [ ] **Step 1: Write the manager spec** `docs/call/refresh.md`

Frontmatter:
```markdown
---
name: call-refresh
description: Use when the manager asks about the refresh button during a call — when it appears, what each tap does (too soon, still ringing, telephony error, result found, call lost), and why a stuck card recovers with one tap.
---
```
Banner + body: the `🔄 Обновить` button exists only while a call is in progress; outcomes as a table (RU/UZ toasts) — pressed too soon → `📞 Подождите, звонок ещё идёт`; still ringing → `📞 Звонок ещё идёт`; telephony error → `⚠️ Ошибка на стороне телефонии, попробуйте через минуту`; result found / already recorded → the card redraws with the result, no toast; call lost (nothing in history) → the card returns to its before-call look so she can call again. Explain the safety net: even if the result was recorded but the screen froze, one tap shows it.

- [ ] **Step 2: Write the system twin** `docs/call/system/refresh.md`

Document the six flows (А–Е) from `trainee/call-refresh.md`: History-API lookup, the too-early threshold (use the code value from `card.py`/`call_service.py`), final-record rule (`state` set AND `secondsFullTime > 0`), phone filter `phone.lstrip("+") in entry.to`, timezone window, `set_result`+`mark_called` vs `clear_calling`. Files: `handlers/card.py` (`on_refresh`), `services/call_service.py` (`refresh`), `render_card.py` (`build_card_keyboard`), `templates/contact_card.py`, `services/protocols.py` (`CallHistoryReader`), `providers/unitalk.py`.

- [ ] **Step 3: Run tests** → PASS.

- [ ] **Step 4: Commit**

```bash
git add docs/call/refresh.md docs/call/system/refresh.md
git commit -m "$(cat <<'EOF'
docs(call): refresh manager skill + system twin

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
EOF
)"
```

---

## Task 10: `disposition` manager spec + system twin

**Files:**
- Create: `docs/call/disposition.md`
- Create: `docs/call/system/disposition.md`

**Source:** design §4.6 + `docs/call/trainee/contact-funnel.md`. Verified button strings (`templates/disposition.py`) — all 13 RU/UZ pairs are in the contact-funnel summary table and grep output; reuse them verbatim. Atomic-failure popup (`disposition.py`): RU `Что-то пошло не так, попробуйте позже. Менеджер уведомлён.` / UZ `Nimadir xato ketdi, keyinroq urinib ko'ring. Menejerga xabar berildi.`. Archive block (`templates/archive.py`): `🗑 Ранее была в архиве` / `🗑 Ранее была в архиве (N раз)` / UZ `🗑 Avval arxivda bo‘lgan` / `🗑 Avval arxivda bo‘lgan (N marta)`.

- [ ] **Step 1: Write the manager spec** `docs/call/disposition.md`

Frontmatter:
```markdown
---
name: call-disposition
description: Use when the manager asks what the buttons after a call do and what happens to the woman next — wants the program, thinking, not interested, man, did not talk, no audio, no answer, busy, switched off, unavailable, blocked, number does not exist, wrong number — including when she comes back, when she goes to Потенциальные, and when she goes to the trash.
---
```
Banner + body: `◀️ К списку` is hidden until she picks a status. After "got through" → 6 buttons; after "not reached" → 7. The fate table in MANAGER words (no statuses/table names): `🟢 Хочет в программу` → Потенциальные (горячая), закреплён; `💬 Интересно, думает` → Потенциальные (тёплая), закреплён; `👎 Не интересно` / `👨 Мужчина` → в мусор; `🔁 Не поговорили` / `🔇 Ничего не слышно` → вернётся через 1 день, 📞 stays; `🔔 Гудки, не берёт` / `☎️ Занято` → вернётся через ~3 дня, 📞 stays; `📴 Абонент выключен` / `⏳ Абонент недоступен` → вернётся через ~3 дня; `🔒 Номер заблокирован` → вернётся через ~30 дней; `🚫 Номер не существует` / `❌ Неправильно набранный номер` → в мусор. Plus: after 5 missed calls in a row she goes to archive and comes back in ~2 months; system errors (no money / all lines busy) show no status buttons, only 📞 + ◀️; a contact added by hand goes straight to Потенциальные and is never called; the atomic-failure popup (quote RU/UZ); the "была в архиве" block (quote RU/UZ).

- [ ] **Step 2: Write the system twin** `docs/call/system/disposition.md`

Document the full Disposition enum, the ANSWER (6) vs non-ANSWER (7) button sets, `apply_disposition` RPC, `noanswer_streak` rules (+1 set; reset on ANSWER; ≥5 → `archived`), lazy timer returns (1/3/30/60 days via `assign_batch`), `move_to_trash` (rejected/wrong_gender/not_exists/wrong_number + dead_number), pinning (`wants_program`/`thinking`), `manually_added`, the logging event `disposition_selected`, and the `disposition_mismatch` log that the audit found DOES NOT exist in code (note it as not-built). Cross-link `system/batch-distribution.md`, `system/calling.md`.

- [ ] **Step 3: Run tests** → PASS.

- [ ] **Step 4: Commit**

```bash
git add docs/call/disposition.md docs/call/system/disposition.md
git commit -m "$(cat <<'EOF'
docs(call): disposition manager skill + system twin

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
EOF
)"
```

---

## Task 11: `tabs` manager spec + system twin

**Files:**
- Create: `docs/call/tabs.md`
- Create: `docs/call/system/tabs.md`

**Source:** design §4.8 + `docs/call/trainee/tab-switching.md`. Verified strings (`libs/templates/main_keyboard.py`): blocked popup RU `Сначала вернитесь на список` / UZ `Avval ro'yxatga qayting`; already-active RU `Эта вкладка уже активна` / UZ `Bu tab allaqachon faol`. Bug-confirmed: the Q&A-unavailable popup is RU-only `⚠️ Q&A недоступен` (`tab_render_coordinator.py`) — manager spec reflects what actually shows; the system twin records it as a bug to fix later.

- [ ] **Step 1: Write the manager spec** `docs/call/tabs.md`

Frontmatter:
```markdown
---
name: call-tabs
description: Use when the manager asks about switching between the call, Потенциальные and helper tabs — when the tabs are blue, green or red, why they turn red on a card or while adding a contact, the popups when switching is blocked or the tab is already active, and how they turn blue again.
---
```
Banner + body: the `[📞][💎][❓]` row on the anchor — active = green, available = blue, blocked = red. 💎/❓ turn red when a contact card is open OR while adding a contact; tapping a red tab shows `Сначала вернитесь на список` / `Avval ro'yxatga qayting`. Tapping the already-active tab shows `Эта вкладка уже активна` / `Bu tab allaqachon faol`. Tabs go blue again on: ◀️ К списку, Cancel in add-contact, a successful Mini App save, and `/start`. Mention the colour is restored on every redraw AND a hard server check blocks switching even if the colour slipped. Note the helper-unavailable popup currently shows only in Russian (`⚠️ Q&A недоступен`).

- [ ] **Step 2: Write the system twin** `docs/call/system/tabs.md`

Document `build_tab_row`/`TabSwitch`/`LOCKED_TABS`/`styled_button` styles (success/primary/danger), the double guard (visible colour + `TabRenderCoordinator.switch_tab` server check), the popups, and the RU-only `⚠️ Q&A недоступен` as a known i18n bug (RU-only string, to fix in a later phase — do NOT fix here). Files: `libs/templates/main_keyboard.py`, `services/tab_render_coordinator.py`, the tab-switch handler.

- [ ] **Step 3: Run tests** → PASS.

- [ ] **Step 4: Commit**

```bash
git add docs/call/tabs.md docs/call/system/tabs.md
git commit -m "$(cat <<'EOF'
docs(call): tabs manager skill + system twin

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
EOF
)"
```

---

## Task 12: `phones` manager spec + update `system/contact-phones.md`

**Files:**
- Create: `docs/call/phones.md`
- Modify: `docs/call/system/contact-phones.md`

**Source:** design §4.9 + `docs/call/trainee/call.md` "Телефонные номера" section + existing `system/contact-phones.md`. Verified icon meanings table (RU/UZ) in `trainee/call.md`.

- [ ] **Step 1: Write the manager spec** `docs/call/phones.md`

Frontmatter:
```markdown
---
name: call-phones
description: Use when the manager asks about the phone block on a card — the order of numbers, the star, the WhatsApp and Telegram icons, the @username line, why the number is plain copyable text, and why only an Uzbek number can be the main one.
---
```
Banner + body: the first line starts with 📞 and the main number; other numbers sit below, indented, without 📞; the main number is always first. Right after each number come the icons (no spaces, in order): `⭐` main (the bot calls this one; only an Uzbek number can be main) · `💬` WhatsApp (opens the WhatsApp chat, clickable via wa.me) · `📱` Telegram (opens the Telegram chat, clickable via t.me). If a number has a Telegram username, a clickable `@username` shows on its own line below (both 📱 and `@username` open the same Telegram chat). The number itself is plain text shown with a leading `+` so the manager can select/copy it and Telegram auto-links "Copy/Add". Include the icon-meaning RU/UZ table.

- [ ] **Step 2: Update `system/contact-phones.md`**

Keep the table/rules; update per design: FK on `contact_phones_trash` references `contacts_trash(trash_id)` (the surrogate key — note migration 012 context as planned/pending if not yet shipped; verify against `db/migrations/`), append-only trash, the migration-011 index. Add a "Card rendering" subsection: `primary_phone()` helper, `⭐/💬/📱` icon assembly, `@username` line, `wa.me`/`t.me` links, E.164 display with leading `+`, only +998 may be primary (`primary_must_be_uz`). Cross-link `docs/call/phones.md` and `docs/potential` card (shared block).

- [ ] **Step 3: Run tests** → PASS. (Watch: `wa.me`/`t.me`/`WhatsApp` are allowed tokens, but avoid `E.164` in the manager file.)

- [ ] **Step 4: Commit**

```bash
git add docs/call/phones.md docs/call/system/contact-phones.md
git commit -m "$(cat <<'EOF'
docs(call): phones manager skill + contact-phones system update

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
EOF
)"
```

---

## Task 13: System-only docs — `batch-distribution` + `db-schema` (NEW), `redis-keys` (rewrite), `sip-cause-codes` + `rules` (update)

**Files:**
- Create: `docs/call/system/batch-distribution.md`
- Create: `docs/call/system/db-schema.md`
- Modify: `docs/call/system/redis-keys.md`
- Modify: `docs/call/system/sip-cause-codes.md`
- Modify: `docs/call/system/rules.md`

These live under `system/` — never scanned by the flat-clean test, never copied as skills. Technical prose; identifiers/paths are expected and fine.

- [ ] **Step 1: `system/batch-distribution.md`** — copy the engine content from `docs/call/trainee/batch-distribution.md` (lifecycle table, `assign_batch`/`resume_batch`/`release_and_get_batch`/`reconcile`, `FOR UPDATE SKIP LOCKED`, lazy timer returns, `calc_start_position`, `/start` orchestration, `contacts` columns). Engine-only — no manager twin (the manager never sees distribution).

- [ ] **Step 2: `system/db-schema.md`** — read `db/migrations/call_bot/*.sql` + `.claude/rules/database.md`; document `contacts`, `contacts_trash`, `contact_phones`, `contact_phones_trash`: columns + types + indexes + the key RPCs (`assign_batch`, `mark_called`, `apply_disposition`, `move_to_trash`, `replace_contact_phones`). Note `last_call_cause`, `pipeline_added_at`, `noanswer_streak`. Cross-link `system/contact-phones.md`, `system/batch-distribution.md`.

- [ ] **Step 3: Rewrite `system/redis-keys.md`** — from the current file + `trainee/contact-funnel.md` Redis section + `trainee/batch-list.md`: drop `onboarding_step` (onboarding removed); the session hash fields (`batch`, `last_contact_id`, `msg_id`, `msg_ids`); the call-state hash per-contact JSON (result, seconds_talk, phone, started_at, before_call_error, lang, cause, **answered**, disposition); the `active_tab`/tab-block fields if present in code (verify); the `call:calling:{telegram_id}` flag; lifecycle: `/start` → `reset_keep_cursor` (clears batch/msg_id, preserves last_contact_id/msg_ids), deactivation → full reset.

- [ ] **Step 4: Update `system/sip-cause-codes.md`** — keep result/error tables; in the Q.850 reference, annotate `FAIL/18`, `FAIL/31`, `FAIL/65` as "currently → `unknown_call_combo`; handled in Phase 83 (retry card + auto-trash), not this phase". Confirm the `dead_number` / `unitalk_busyout` log levels match code (`busyout` = WARNING). Remove any stale "future" notes that contradict shipped behaviour.

- [ ] **Step 5: Update `system/rules.md`** — remove Telethon / onboarding / `telegram-message` / `telegram-folders` / `call-status-sheets` references and the "Обновление инструкции (OnboardingTemplates)" mandate (onboarding removed). Fix the `/start` description to `reset_keep_cursor`. Keep the genuinely-current architecture notes (one edited message, `_t(ru,uz)`, Redis state, `TraineeAction`).

- [ ] **Step 6: Run tests**

Run: `python -m pytest tests/libs/docs/test_docs_flat_clean.py tests/libs/scripts/test_setup_qa_assistant.py -q`
Expected: PASS (system docs are invisible to both — this just confirms nothing leaked).

- [ ] **Step 7: Commit**

```bash
git add docs/call/system/batch-distribution.md docs/call/system/db-schema.md docs/call/system/redis-keys.md docs/call/system/sip-cause-codes.md docs/call/system/rules.md
git commit -m "$(cat <<'EOF'
docs(call): system twins — batch-distribution, db-schema, redis-keys, sip, rules

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
EOF
)"
```

---

## Task 14: Delete stale specs (`trainee/` all 11, `system/call-log.md`)

**Files:**
- Delete: `docs/call/trainee/` (all 11 `.md`)
- Delete: `docs/call/system/call-log.md`

Content has been extracted in Tasks 4–13. `trainee/{edit-contact,telegram-message,telegram-folders,onboarding}.md` describe features that DO NOT exist in code (audit §2.1). `system/call-log.md` describes a `call_bot.call_log` table that does not exist.

- [ ] **Step 1: Delete**

Run:
```bash
git rm docs/call/trainee/*.md docs/call/system/call-log.md
```

- [ ] **Step 2: Run the full relevant suite + the two locks**

Run: `python -m pytest tests/libs/docs/test_docs_flat_clean.py tests/libs/scripts/test_setup_qa_assistant.py -q && grep -rn "trainee/\|call-log\|telethon\|onboarding" docs/call/*.md docs/call/system/*.md`
Expected: tests PASS; the grep finds NO live cross-references to deleted files (fix any dangling link in a system doc before committing).

- [ ] **Step 3: Commit**

```bash
git commit -m "$(cat <<'EOF'
docs(call): delete stale trainee specs + non-existent call-log table doc

The 11 trainee/ specs are superseded by the manager/system pairs; four of them
(edit-contact, telegram-message, telegram-folders, onboarding) describe features
that were never built or were removed. call-log documents a table that does not
exist. Source of truth is the code.

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
EOF
)"
```

---

## Task 15: Rewrite the assistant brain `assistant-claude.md`

**Files:**
- Modify: `docs/qa/system/assistant-claude.md`

**Source:** design §5 + the current file. The assistant now covers BOTH surfaces: обзвон via Skills, Потенциальные via rules (already loaded). It can invoke the `Skill` tool but cannot Read.

- [ ] **Step 1: Replace the content**

Write the new system prompt covering:
- **Role** — answers manager/owner questions about **Обзвон** AND **Потенциальные**. Nothing else.
- **Обзвон knowledge = Skills** — "For an обзвон question: first open the `specs-index` skill to see the topic list, find the matching topic, open that one skill, and answer strictly from its content. Do not answer обзвон from memory." (The Skill tool loads the spec body; Read is denied on purpose.)
- **Потенциальные knowledge = rules** — already loaded at session start; answer those from the loaded rules; `pipeline-guide` for the big picture, the track files for specifics.
- **Boundaries** (unchanged intent) — only what is in the specs/skills; never invent or guess; never read files, code, the database, the webapp internals, or deployment; if asked about those, say it only covers Обзвон and Потенциальные; ambiguous → ask to clarify; answer in the manager's language (RU↔UZ, follow the latest message); write button names and status phrases IN FULL, verbatim; never mention code, files, databases, or technical terms.
- **Formatting/Style** — keep the existing Markdown + concise guidance.

- [ ] **Step 2: Run the setup test (it locks CLAUDE.md == this file)**

Run: `python -m pytest tests/libs/scripts/test_setup_qa_assistant.py::test_claude_md_built_from_assistant_prompt -q`
Expected: PASS.

- [ ] **Step 3: Commit**

```bash
git add docs/qa/system/assistant-claude.md
git commit -m "$(cat <<'EOF'
docs(qa): assistant brain covers обзвон (Skills) + потенциальные (rules)

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
EOF
)"
```

---

## Task 16 (FINAL): 100%-vs-code re-review + finalize specs

This is the phase's mandatory final task: re-review BOTH projections ("what did we miss — is every outcome covered?") and finalize all specs to match shipped code 100%.

- [ ] **Step 1: Run the whole relevant suite end-to-end + the live script**

Run:
```bash
python -m pytest tests/libs/docs/ tests/libs/scripts/ -q
bash scripts/setup_qa_assistant.sh && ls -R qa-assistant/.claude/skills && cat qa-assistant/.claude/skills/specs-index/SKILL.md && rm -rf qa-assistant
```
Expected: all tests PASS; `skills/` contains exactly the 9 `call-*` folders + `specs-index`; the index lists all 9; `settings.json` has `allow:["Skill"]`. Confirm each `SKILL.md` is ≤500 lines: `wc -l docs/call/*.md` (any over 500 → trim by moving detail to its system twin).

- [ ] **Step 2: Manager-spec coverage audit (against code, no subagents)**

For each of the 9 manager specs, re-verify against `call_bot/` that EVERY outcome is covered and EVERY RU/UZ string is byte-exact. Checklist of audit hot-spots:
- Anchor text both languages (`main_message_service.py`).
- `add-contact`: all THREE ownership outcomes + 4 format errors + name/phone rules + `primary_must_be_uz`.
- `calling`: the full (state,cause) table incl. NOMONEY/BUSYOUT staying blue with 📞; before-call SIP errors; `✏️` visibility incl. trash exclusion; "была в архиве" block strings.
- `disposition`: 6-vs-7 buttons, all 13 strings, timer words, atomic-failure popup, 5-streak archive.
- `tabs`: red-lock triggers + both popups + the RU-only helper-unavailable note.
- `phones`: icon order, `⭐` only-+998, `@username` line, leading `+`.
- `refresh`: the too-early threshold value matches code (reconcile the 5s-vs-15s design/source discrepancy against `card.py`).
- `telephony`: the three SIP messages verbatim.
- `batch-list`: header/empty/exhausted strings + custom-emoji badge condition.
Fix any drift inline in the spec (and its system twin). Re-run Step 1 after edits.

- [ ] **Step 3: System-spec drift sweep**

Confirm `system/` twins describe ONLY shipped behaviour: no Telethon, no onboarding, no `call_log` table, no Google Sheets side effects, `disposition_mismatch` marked as not-built, `FAIL/18,31,65` marked phase-83. `grep -rn "telethon\|call_log\|onboarding_step\|sheets_created\|disposition_mismatch" docs/call/` should only appear inside explicit "removed / not built" annotations.

- [ ] **Step 4: Final commit (if Steps 2–3 made edits)**

```bash
git add docs/call/
git commit -m "$(cat <<'EOF'
docs(call): finalize call skills 100% vs shipped code

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>
EOF
)"
```

- [ ] **Step 5: Phase completion bookkeeping**

The `### call_bot` backlog in `.claude/rules/development-plan.md` has no row for this phase (it predates the backlog), so there is no row to delete — confirm by reading the backlog. If a row exists, deleting it is the ONLY allowed edit to that file. Then output the post-work handoff (below).

---

## Self-Review (run by the plan author)

**1. Spec coverage vs design.** Every design §4 manager skill (4.1–4.9) → a Task (5, 6, 7, 8, 9, 10, 11, 12, and add-contact in 4). Every §7 file-map row → a Task: NEW pairs (Tasks 4,6,7,8,9,10,11,12), system-only `batch-distribution`/`db-schema` (13), rewrites `redis-keys`/`assistant-claude.md`/script/tests (13,15,1,2,3), updates `sip-cause-codes`/`rules`/`contact-phones` (13,12), deletions `call-log`+`trainee/` (14), `error-reporting`/`i18n-mapping`/`log-module-tag` verified (16-Step3). Infra §5 → Tasks 1,15. Drift-locks §6 → Tasks 2,3. No gap.

**2. Placeholder scan.** Bot strings are inlined verbatim from grep; where the file holds the canonical multi-line UZ (batch-list header/exhausted) the step says "open the file and paste verbatim" with the exact RU shown and the file/line source — that is a verified pointer, not a TBD. Each task has exact paths, exact frontmatter, exact test commands + expected output.

**3. Type/name consistency.** Skill names are uniformly `call-<basename>`; folders `call-<basename>`; `specs-index` is the only non-`call-` skill. Test helper `_flat_call_specs` uses `.stem`, matching `f"call-{stem}"` everywhere. `allow:["Skill"]` and `_EXPECTED_DENY` are consistent between script and test. The frontmatter regex `name == call-{f.stem}` matches the script's `skill="$proj-$base"`.

---

## Post-work handoff (emit after Task 16)

```
Phase call-skills-rewrite — continue with Post-work (clean session, strict order, no parallel).
Read:
- CLAUDE.md
- .claude/rules/development-plan.md
- docs/plans/2026-06-01-call-skills-rewrite-design.md
- docs/plans/2026-06-01-call-skills-rewrite.md

Done so far: 9 call manager skills + system twins written; setup_qa_assistant.sh generic (skills for call + specs-index + allow Skill, potential→rules unchanged); both drift-lock tests rewritten/extended; stale trainee specs + call-log deleted; assistant-claude.md covers обзвон (Skills) + потенциальные (rules); finalized 100% vs code.
Next: run post-work in order — /lint → /test-quality → /audit → /pr-review-toolkit:review-pr (subagents REQUIRED; skip+report if unavailable) → /commit.
Watch out for: this phase changed NO bot code — lint/audit scope is the two test files + bash; the real review surface is the docs (manager-clean + system-complete + frontmatter). Verify `bash scripts/setup_qa_assistant.sh` produces 9 call-* skills + specs-index with allow:[Skill]. Do not touch CLAUDE.md / .claude/rules/* (owner-locked).
```
