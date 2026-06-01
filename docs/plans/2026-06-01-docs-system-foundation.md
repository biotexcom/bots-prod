# Docs `system/` Foundation + Dual-Spec + Script Fixes — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Run in MAIN context — no subagents (project rule).

**Goal:** Introduce the `docs/<project>/system/` separation, relocate every non-manager doc into it, fix the two deploy-time setup scripts atomically with the moves, and lock the new structure with three auto-discovering drift-lock tests.

**Architecture:** Pure documentation + shell-script + test phase. ZERO bot-code change, ZERO behaviour change. The in-bot assistant globs `docs/potential/*.md` **non-recursively**, so any `system/` subfolder is automatically invisible — no name blacklist needed. The only behavioural side-effect is REMOVING the current leak (5 `potential-normalizer-*.md` internal-prompt files stop being picked up by the assistant).

**Tech Stack:** Bash (`setup_*.sh`), pytest (drift-lock tests using `pathlib` + `re` + `subprocess`), `git mv`.

---

## Read before executing — audit trail (MANDATORY)

**Skills READ in main context:**
- `superpowers:writing-plans` — process skill for this step.
- `python-testing-strategies` (`~/.claude/skills/...`) — phase writes 3 new pytest drift-lock tests; confirmed AAA, one-concept-per-test, no-sleep, fixture conventions. (Tests here are sync structural asserts + `subprocess` — no async/Dishka/Mock machinery needed.)

**Skills SKIPPED with proof:**
- `python-design-patterns` — no new classes/abstractions/hierarchies; tests are plain module functions.
- `python-performance` — no perf-sensitive code; tests run a few file reads + 2 subprocess calls.
- `postgres-patterns` — no SQL, no migrations; `db-schema.md` is **moved verbatim**, not edited.
- `python-layered-architecture` — no app modules/layers touched; only `docs/`, `scripts/`, `tests/`.
- `python-idioms` — test code is trivial `pathlib`/`re`; no app Python.
- `async-python-patterns` — no async code.
- `error-handling-patterns` — no `try/except`/retry in app code; scripts keep existing `set -euo pipefail`.
- `fastapi-patterns` — no routes.
- `docker-patterns` / `docker-networking-images` — no Dockerfile/compose change.
- `redis-patterns` — no Redis code (`redis-keys.md` is under `call/system/`, untouched).
- `telegram-features` — no bot/handler code.
- `structured-logging` — no logging code; `logging-events.md` is **moved verbatim**, not edited.
- `test-quality` — drift-locks are deterministic structural asserts; mutation/property analysis adds no value to "file is/ isn't where expected."
- All `webapp-*` / `ios-telegram-style` / `mobile-form-ux` / `js-performance` / `telegram-webapp` — no frontend/webapp files.

---

## File Structure

**Moves (git mv — preserve history):**
| From | To |
|---|---|
| `docs/potential/qa-claude.md` | `docs/qa/system/assistant-claude.md` (assistant prompt — outside the non-recursive glob, like the normalizer prompt) |
| `docs/qa/claude-code-errors-and-compaction.md` | `docs/qa/system/claude-code-errors-and-compaction.md` (technical S49 spec) |
| `docs/potential/db-schema.md` | `docs/potential/system/db-schema.md` |
| `docs/potential/logging-events.md` | `docs/potential/system/logging-events.md` |
| `docs/potential/potential-normalizer-claude.md` | `docs/potential/system/normalizer/potential-normalizer-claude.md` |
| `docs/potential/potential-normalizer-formatting.md` | `docs/potential/system/normalizer/potential-normalizer-formatting.md` |
| `docs/potential/potential-normalizer-glossary.md` | `docs/potential/system/normalizer/potential-normalizer-glossary.md` |
| `docs/potential/potential-normalizer-examples.md` | `docs/potential/system/normalizer/potential-normalizer-examples.md` |
| `docs/potential/potential-normalizer-tracks.md` | `docs/potential/system/normalizer/potential-normalizer-tracks.md` |
| `docs/call/rules.md` | `docs/call/system/rules.md` |

**New files/dirs:**
- `docs/ad_telegram/system/.gitkeep` — empty `system/` dir, ready for future tech specs.
- `docs/potential/system/transfer.md` — NEW system spec receiving `transfer.md`'s technical `Event` section (dual-spec pair demo).
- `tests/libs/docs/__init__.py`, `tests/libs/docs/test_docs_system_structure.py` (move-lock), `tests/libs/docs/test_docs_flat_clean.py` (no-tech-markers).
- `tests/libs/scripts/__init__.py`, `tests/libs/scripts/test_setup_qa_assistant.py`, `tests/libs/scripts/test_setup_potential_normalizer.py`.

**Modified files:**
- `scripts/setup_qa_assistant.sh` — source `CLAUDE.md` from `docs/qa/system/assistant-claude.md`; drop `EXCLUDE`; glob stays `docs/potential/*.md` (non-recursive). **No `${proj}-` prefix** (deferred to content phase: it would break the assistant prompt's bare `pipeline-guide.md` reference, and is useless with a single globbed project — YAGNI).
- `scripts/setup_potential_normalizer.sh` — 5 source paths → `docs/potential/system/normalizer/`.
- `docs/potential/transfer.md` — remove technical `## 5. Event` section (moved to `system/transfer.md`); rephrase `edit_message` in §2.
- `docs/potential/list.md` — rephrase `status_icon`/`domain_icon` placeholders; drop `main-card.md` doc-link filename (3×).
- `docs/potential/track-c.md` — drop `main-card.md` doc-link filename.
- `docs/call/add-contact.md` — rephrase `edit_message`.

**Tests run in the default `tests/libs/` scope** (`pytest tests/call_bot/ tests/libs/ tests/potential/`), so they execute in every post-work run.

---

## Scope decisions locked during planning (deviations from the design)

1. **Test §7.1 = TWO tests, both kept, per user:** (a) move-lock ("right place"), (b) no-technical-markers ("no tech words"). Both auto-discover files (glob, not hardcoded lists) → future flat files are covered automatically.
2. **No-tech-markers test is MAXIMALLY STRICT** — beyond an explicit keyword list it forbids snake_case identifiers (`x_y`), function-call patterns (`name(`), CamelCase identifiers, dotted code idents (`a.b`), file paths (`a/b.ext`), and fenced ```lang code blocks. A tiny `_ALLOW` set exempts genuine manager-facing product tokens (`WhatsApp`, `WebApp`, `wa.me`, `t.me`) so they never false-positive — now or in future obzvon specs.
3. **`_KNOWN_DIRTY` baseline = `{main-card.md, terminal.md, track-b.md}`** — heavy technical content (171 / 16 / 14 strict hits) whose clean manager/system split is content-phase work (design §9). A ratchet test forces each entry out the moment it becomes clean; the baseline may ONLY shrink.
4. **Cleaned in THIS phase (cheap point edits, empirically verified → 0 strict hits):** `list.md`, `transfer.md` (+ new `system/transfer.md`), `track-c.md`, `add-contact.md`.
5. **No `${proj}-` filename prefix in Phase 1** (see File Structure note).

---

### Task 1: Move-lock structural test

**Files:**
- Create: `tests/libs/docs/__init__.py`
- Create: `tests/libs/docs/test_docs_system_structure.py`

- [ ] **Step 1: Create the package marker**

```bash
mkdir -p tests/libs/docs
: > tests/libs/docs/__init__.py
```

- [ ] **Step 2: Write the failing test**

`tests/libs/docs/test_docs_system_structure.py`:

```python
"""Lock the docs/<project>/system/ relocation (Phase: docs-system-foundation).

These assert WHERE files live after the move. They go green only once Task 4
(the atomic relocation + script edits) has run.
"""
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]  # tests/libs/docs/ -> repo root
_DOCS = _ROOT / "docs"


def test_repo_root_resolved():
    assert (_DOCS).is_dir(), f"docs/ not found from {_ROOT}"


def test_assistant_prompt_moved_to_docs_root():
    assert (_DOCS / "assistant-claude.md").is_file()
    assert not (_DOCS / "potential" / "qa-claude.md").exists()


def test_potential_system_files_relocated():
    sys_dir = _DOCS / "potential" / "system"
    assert (sys_dir / "db-schema.md").is_file()
    assert (sys_dir / "logging-events.md").is_file()
    assert not (_DOCS / "potential" / "db-schema.md").exists()
    assert not (_DOCS / "potential" / "logging-events.md").exists()


def test_normalizer_prompt_files_relocated():
    norm_dir = _DOCS / "potential" / "system" / "normalizer"
    for stem in ("claude", "formatting", "glossary", "examples", "tracks"):
        name = f"potential-normalizer-{stem}.md"
        assert (norm_dir / name).is_file(), f"missing {name} under system/normalizer/"
        assert not (_DOCS / "potential" / name).exists(), f"{name} still flat"


def test_call_rules_relocated():
    assert (_DOCS / "call" / "system" / "rules.md").is_file()
    assert not (_DOCS / "call" / "rules.md").exists()


def test_ad_telegram_system_dir_exists():
    assert (_DOCS / "ad_telegram" / "system").is_dir()
```

- [ ] **Step 3: Run it — expect RED (files not moved yet)**

Run: `pytest tests/libs/docs/test_docs_system_structure.py -q`
Expected: FAIL — `test_assistant_prompt_moved_to_docs_root` etc. fail (files still at old paths). `test_repo_root_resolved` passes.

---

### Task 2: `setup_qa_assistant.sh` isolation test

**Files:**
- Create: `tests/libs/scripts/__init__.py`
- Create: `tests/libs/scripts/test_setup_qa_assistant.py`

- [ ] **Step 1: Create the package marker**

```bash
mkdir -p tests/libs/scripts
: > tests/libs/scripts/__init__.py
```

- [ ] **Step 2: Write the failing test**

`tests/libs/scripts/test_setup_qa_assistant.py`:

```python
"""Lock setup_qa_assistant.sh output (Phase: docs-system-foundation).

Runs the REAL script inside a throwaway copy of scripts/ + docs/ so PROJECT_ROOT
resolves to tmp_path and nothing in the repo is touched.
"""
import shutil
import subprocess
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]  # tests/libs/scripts/ -> repo root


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


def test_claude_md_built_from_assistant_prompt(tmp_path):
    qa = _run_in_sandbox(tmp_path)
    built = (qa / "CLAUDE.md").read_text(encoding="utf-8")
    source = (tmp_path / "docs" / "assistant-claude.md").read_text(encoding="utf-8")
    assert built == source


def test_rules_equal_flat_potential_specs(tmp_path):
    qa = _run_in_sandbox(tmp_path)
    rules = {p.name for p in (qa / ".claude" / "rules").glob("*.md")}
    flat = {p.name for p in (tmp_path / "docs" / "potential").glob("*.md")}
    assert rules == flat, f"rules != flat potential specs; diff={rules ^ flat}"


def test_no_system_file_leaks_into_rules(tmp_path):
    qa = _run_in_sandbox(tmp_path)
    rules = {p.name for p in (qa / ".claude" / "rules").glob("*.md")}
    # Every basename under any docs/**/system/** must be absent from rules.
    system_names = {p.name for p in (tmp_path / "docs").glob("**/system/**/*.md")}
    leaked = rules & system_names
    assert not leaked, f"system/ files leaked into assistant rules: {leaked}"
    # Explicit belt-and-braces: the known relocated files must not appear.
    for forbidden in ("db-schema.md", "logging-events.md", "qa-claude.md"):
        assert forbidden not in rules
    assert not any(n.startswith("potential-normalizer-") for n in rules)
```

- [ ] **Step 3: Run it — expect RED**

Run: `pytest tests/libs/scripts/test_setup_qa_assistant.py -q`
Expected: FAIL — current script `cp`s from `docs/potential/qa-claude.md` (no `assistant-claude.md` yet → `cp` errors → `returncode != 0`), and current rules still include `db-schema.md` etc.

---

### Task 3: `setup_potential_normalizer.sh` isolation test

**Files:**
- Create: `tests/libs/scripts/test_setup_potential_normalizer.py`

- [ ] **Step 1: Write the failing test**

`tests/libs/scripts/test_setup_potential_normalizer.py`:

```python
"""Lock setup_potential_normalizer.sh output (Phase: docs-system-foundation)."""
import shutil
import subprocess
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]


def _run_in_sandbox(tmp_path: Path) -> Path:
    shutil.copytree(_ROOT / "scripts", tmp_path / "scripts")
    shutil.copytree(_ROOT / "docs", tmp_path / "docs")
    result = subprocess.run(
        ["bash", str(tmp_path / "scripts" / "setup_potential_normalizer.sh")],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (
        f"script failed:\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    )
    return tmp_path / "potential-normalizer"


def test_claude_md_built_from_system_normalizer_source(tmp_path):
    norm = _run_in_sandbox(tmp_path)
    built = (norm / "CLAUDE.md").read_text(encoding="utf-8")
    source = (
        tmp_path / "docs" / "potential" / "system" / "normalizer"
        / "potential-normalizer-claude.md"
    ).read_text(encoding="utf-8")
    assert built == source


def test_four_rule_files_present(tmp_path):
    norm = _run_in_sandbox(tmp_path)
    rules = {p.name for p in (norm / ".claude" / "rules").glob("*.md")}
    assert rules == {
        "potential-normalizer-formatting.md",
        "potential-normalizer-glossary.md",
        "potential-normalizer-examples.md",
        "potential-normalizer-tracks.md",
    }
```

- [ ] **Step 2: Run it — expect RED**

Run: `pytest tests/libs/scripts/test_setup_potential_normalizer.py -q`
Expected: FAIL — the source files are not under `system/normalizer/` yet, so the equality assertion (and the moved-source read) fails.

---

### Task 4: Atomic relocation + script edits (single commit)

**Files:**
- Move: 9 files (see File Structure table)
- Create: `docs/ad_telegram/system/.gitkeep`
- Modify: `scripts/setup_qa_assistant.sh`, `scripts/setup_potential_normalizer.sh`

> ⚠️ Moves and script edits MUST land in ONE commit. The setup scripts run on every deploy build; moved files with stale script paths would break an idempotent re-run.

- [ ] **Step 1: Create target dirs and perform the moves**

```bash
cd "$(git rev-parse --show-toplevel)"
mkdir -p docs/potential/system/normalizer docs/ad_telegram/system
# docs/call/system already exists
git mv docs/potential/qa-claude.md                       docs/assistant-claude.md
git mv docs/potential/db-schema.md                       docs/potential/system/db-schema.md
git mv docs/potential/logging-events.md                  docs/potential/system/logging-events.md
git mv docs/potential/potential-normalizer-claude.md     docs/potential/system/normalizer/potential-normalizer-claude.md
git mv docs/potential/potential-normalizer-formatting.md docs/potential/system/normalizer/potential-normalizer-formatting.md
git mv docs/potential/potential-normalizer-glossary.md   docs/potential/system/normalizer/potential-normalizer-glossary.md
git mv docs/potential/potential-normalizer-examples.md   docs/potential/system/normalizer/potential-normalizer-examples.md
git mv docs/potential/potential-normalizer-tracks.md     docs/potential/system/normalizer/potential-normalizer-tracks.md
git mv docs/call/rules.md                                docs/call/system/rules.md
: > docs/ad_telegram/system/.gitkeep
git add docs/ad_telegram/system/.gitkeep
```

- [ ] **Step 2: Rewrite `scripts/setup_qa_assistant.sh`**

Replace the ENTIRE file with:

```bash
#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
QA_DIR="$PROJECT_ROOT/qa-assistant"

echo "Setting up qa-assistant project (refreshing specs)..."
mkdir -p "$QA_DIR/.claude"

# Own git repo so Claude Code reads THIS CLAUDE.md, not the parent's.
# Idempotent: init only when absent so re-runs (every deploy build) are safe.
[ -d "$QA_DIR/.git" ] || git init "$QA_DIR" --quiet

# Always rebuild rules from the CURRENT specs: wipe first so the copy
# overwrites stale files AND drops specs that were removed upstream.
rm -rf "$QA_DIR/.claude/rules"
mkdir -p "$QA_DIR/.claude/rules"

# Copy the manager specs into .claude/rules/ — auto-loaded at session start.
# The glob is NON-RECURSIVE, so docs/potential/system/** (db-schema, logging
# events, the LLM-normalizer prompt) stays invisible to the assistant — no
# name blacklist needed.
for f in "$PROJECT_ROOT"/docs/potential/*.md; do
    [ -f "$f" ] || continue
    cp "$f" "$QA_DIR/.claude/rules/$(basename "$f")"
done

# CLAUDE.md is the assistant's system prompt. It lives at the docs/ root,
# OUTSIDE every docs/<project>/*.md glob, so it is never copied as a rule.
cp "$PROJECT_ROOT/docs/assistant-claude.md" "$QA_DIR/CLAUDE.md"

cat > "$QA_DIR/.claude/settings.json" << 'SETTINGS'
{
  "permissions": {
    "deny": ["Edit", "Write", "Bash", "NotebookEdit", "Read"]
  }
}
SETTINGS

echo "Done. qa-assistant/ specs refreshed at $QA_DIR"
```

- [ ] **Step 3: Edit `scripts/setup_potential_normalizer.sh` source paths**

Replace the five `cp` lines (current lines 19-23) with:

```bash
cp "$PROJECT_ROOT/docs/potential/system/normalizer/potential-normalizer-claude.md" "$NORM_DIR/CLAUDE.md"
cp "$PROJECT_ROOT/docs/potential/system/normalizer/potential-normalizer-formatting.md" "$NORM_DIR/.claude/rules/"
cp "$PROJECT_ROOT/docs/potential/system/normalizer/potential-normalizer-glossary.md" "$NORM_DIR/.claude/rules/"
cp "$PROJECT_ROOT/docs/potential/system/normalizer/potential-normalizer-examples.md" "$NORM_DIR/.claude/rules/"
cp "$PROJECT_ROOT/docs/potential/system/normalizer/potential-normalizer-tracks.md" "$NORM_DIR/.claude/rules/"
```

- [ ] **Step 4: Run Tasks 1-3 tests — expect GREEN**

Run: `pytest tests/libs/docs/test_docs_system_structure.py tests/libs/scripts/ -q`
Expected: PASS (all move-lock + both script-isolation tests green).

- [ ] **Step 5: Sanity-check the existing normalizer-prompt test still passes**

Run: `pytest tests/potential/test_normalizer_prompt_no_confirm_line.py -q`
Expected: PASS — it reads the GENERATED `potential-normalizer/.claude/rules/...`, untouched by this phase. (The generated `potential-normalizer/` and `qa-assistant/` dirs are regenerated by the scripts; this phase only changes their SOURCE paths.)

- [ ] **Step 6: Commit (atomic)**

```bash
git add docs/ scripts/setup_qa_assistant.sh scripts/setup_potential_normalizer.sh \
        tests/libs/docs/ tests/libs/scripts/
git commit -m "docs: introduce docs/<project>/system/ + relocate non-manager specs; fix setup scripts

- move db-schema, logging-events, 5 normalizer-prompt files, call/rules into system/
- move qa-claude.md -> docs/assistant-claude.md (assistant system prompt)
- setup_qa_assistant.sh: source CLAUDE.md from assistant-claude.md, drop EXCLUDE,
  non-recursive glob hides system/ (removes the normalizer-prompt leak)
- setup_potential_normalizer.sh: source 5 files from system/normalizer/
- lock structure + script output with auto-discovering drift-lock tests

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 5: Maximally-strict no-technical-markers drift-lock + clean 4 cheap files

**Files:**
- Create: `tests/libs/docs/test_docs_flat_clean.py`
- Modify: `docs/potential/list.md`, `docs/potential/transfer.md`, `docs/potential/track-c.md`, `docs/call/add-contact.md`
- Create: `docs/potential/system/transfer.md`

- [ ] **Step 1: Write the failing strict drift-lock test**

`tests/libs/docs/test_docs_flat_clean.py`:

```python
"""Manager-level docs (flat docs/<project>/*.md) carry NO technical content.

MAXIMALLY STRICT: beyond an explicit keyword list it forbids snake_case
identifiers, function-call patterns, CamelCase identifiers, dotted code idents,
file paths, and fenced ```lang code blocks. `_ALLOW` strips genuine
manager-facing product tokens before the scan so they never false-positive.

Files are auto-discovered (glob) — new flat files are covered automatically.
system/ is excluded by the non-recursive glob. `_KNOWN_DIRTY` is a SHRINKING
baseline of files still awaiting a manager/system split (content phase); the
ratchet test forces each entry out the moment that file becomes clean.
"""
import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
_DOCS = _ROOT / "docs"
_PROJECTS = ("potential", "call", "ad_telegram")

# Heavy technical content, to be split into manager/system pairs in the content
# phase. This set may ONLY shrink (enforced by the ratchet test below).
_KNOWN_DIRTY = {"main-card.md", "terminal.md", "track-b.md"}

# Genuine manager-facing product tokens — stripped before the strict scan.
_ALLOW = re.compile(r"\bWhatsApp\b|\bWebApp\b|\bwa\.me\b|\bt\.me\b")

_FORBIDDEN = re.compile(
    r"""(?xm)
      ^```[A-Za-z]+                          # fenced code block with a language
    | \b[a-z]+_[a-z0-9_]+\b                  # snake_case identifier (x_y)
    | \b[a-z_][a-z0-9_]*\(                   # function-call pattern  name(
    | \b[A-Z][a-z0-9]+[A-Z][A-Za-z0-9]*\b   # CamelCase identifier
    | \b[a-z_][a-z0-9_]*\.[a-z_][a-z0-9_]+   # dotted code ident  a.b
    | \b[\w-]+/[\w/.-]*\.\w+                 # file path  a/b.ext
    | \bRedis\b | \bDishka\b | \bjsonb\b | \bRPC\b
    | ^\#\#\s*Файлы                          # "## Файлы" tech heading
    """
)


def _flat_md_files():
    for proj in _PROJECTS:
        d = _DOCS / proj
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.md")):  # non-recursive: system/ excluded
            yield f


def _hits(path: Path) -> list[str]:
    text = _ALLOW.sub(" ", path.read_text(encoding="utf-8"))
    return _FORBIDDEN.findall(text)


def test_flat_manager_specs_have_no_technical_content():
    offenders = {}
    for f in _flat_md_files():
        if f.name in _KNOWN_DIRTY:
            continue
        hits = _hits(f)
        if hits:
            offenders[str(f.relative_to(_ROOT))] = sorted(set(hits))
    assert not offenders, f"technical content in manager specs: {offenders}"


def test_known_dirty_baseline_only_shrinks():
    """Ratchet: a baseline file that is gone OR already clean must be removed."""
    for name in _KNOWN_DIRTY:
        matches = [f for f in _flat_md_files() if f.name == name]
        assert matches, f"{name} in _KNOWN_DIRTY but not a flat file — remove it"
        assert _hits(matches[0]), f"{name} is now clean — remove it from _KNOWN_DIRTY"
```

- [ ] **Step 2: Run it — expect RED**

Run: `pytest tests/libs/docs/test_docs_flat_clean.py -q`
Expected: FAIL — `test_flat_manager_specs_have_no_technical_content` reports offenders:
`list.md` (`card.md`, `domain_icon`, `status_icon`), `transfer.md` (`candidate_events`, `created_by`, `edit_message`, `event_type`, `to_manager_id`, …), `track-c.md` (`card.md`), `add-contact.md` (`edit_message`). The 3 baseline files are skipped; the ratchet test passes.

- [ ] **Step 3: Move `transfer.md` §5 into a new system spec + clean §2**

Create `docs/potential/system/transfer.md`:

```markdown
# Transfer contact — system spec

Technical reference for the manager spec `docs/potential/transfer.md`.

## Event

On a transfer, exactly one event is written:
- `candidate_events`: `event_type = "contact_reassigned"`, `payload = {"to_manager_id": N, "to_manager_name": "..."}`, `created_by = current manager telegram_id`.
```

In `docs/potential/transfer.md` §2 (line ~19), replace:

```markdown
Pressing `[🔄 Передать]` → edit_message. Card header and track lines stay the same. Buttons replaced with manager list:
```

with:

```markdown
Pressing `[🔄 Передать]` → the screen is edited in place. Card header and track lines stay the same. Buttons replaced with manager list:
```

In the same file, DELETE the trailing `## 5. Event` section. Replace:

```markdown
## 4. Back

`[◀ Назад]` / `[◀ Orqaga]` → edit → main card (all track buttons). No DB changes.

## 5. Event

`candidate_events`: `event_type = "contact_reassigned"`, `payload = {"to_manager_id": N, "to_manager_name": "..."}`, `created_by = current manager telegram_id`.
```

with:

```markdown
## 4. Back

`[◀ Назад]` / `[◀ Orqaga]` → edit → main card (all track buttons). No data changes.
```

- [ ] **Step 4: Clean `docs/potential/list.md`**

(a) The three `(see \`main-card.md\`)` doc-links (lines ~102, ~124, ~603) — replace EACH occurrence of:

```
(see `main-card.md`)
```

with:

```
(see the main card)
```

(b) Line ~171 — replace:

```markdown
`💤 {status_icon} {domain_icon} {date}` + optional blockquote + optional coke counter.
```

with:

```markdown
`💤 {outcome} {action} {date}` + optional blockquote + optional coke counter.
```

(c) Line ~173 — replace:

```markdown
**status_icon** — outcome of the last closed action:
```

with:

```markdown
**Outcome icon** — outcome of the last closed action:
```

(d) Line ~180 — replace:

```markdown
**domain_icon** — icon of the most recently closed action (by close date desc). Same-date tiebreak: the action that the trainee closed **last** wins (most recent click).
```

with:

```markdown
**Action icon** — icon of the most recently closed action (by close date desc). Same-date tiebreak: the action that the trainee closed **last** wins (most recent click).
```

- [ ] **Step 5: Clean `docs/potential/track-c.md`**

Line ~110 — replace:

```markdown
Track C always has accordion (task description). On the main card, Track C line renders FIRST (before A, B, D) — see `main-card.md`.
```

with:

```markdown
Track C always has accordion (task description). On the main card, Track C line renders FIRST (before A, B, D) — see the main card.
```

- [ ] **Step 6: Clean `docs/call/add-contact.md`**

Line ~74 — replace:

```markdown
Everything happens via edit_message on the main message. No new messages created (except manager's phone input which is immediately deleted).
```

with:

```markdown
Everything happens by editing the main message in place. No new messages created (except manager's phone input which is immediately deleted).
```

- [ ] **Step 7: Run the drift-lock + the move-lock — expect GREEN**

Run: `pytest tests/libs/docs/ -q`
Expected: PASS — the 4 cleaned files hit zero strict markers; baseline ratchet satisfied (`main-card.md`, `terminal.md`, `track-b.md` still dirty → stay in `_KNOWN_DIRTY`); structure test still green.

- [ ] **Step 8: Belt-and-braces — confirm the 4 cleaned files are clean**

Run this exact check (mirrors the test's strict regex + allowlist):

```bash
python3 - <<'PY'
import re
from pathlib import Path
ALLOW = re.compile(r"\bWhatsApp\b|\bWebApp\b|\bwa\.me\b|\bt\.me\b")
FORB = re.compile(r"""(?xm)
   ^```[A-Za-z]+ | \b[a-z]+_[a-z0-9_]+\b | \b[a-z_][a-z0-9_]*\(
 | \b[A-Z][a-z0-9]+[A-Z][A-Za-z0-9]*\b | \b[a-z_][a-z0-9_]*\.[a-z_][a-z0-9_]+
 | \b[\w-]+/[\w/.-]*\.\w+ | \bRedis\b | \bDishka\b | \bjsonb\b | \bRPC\b | ^\#\#\s*Файлы
""")
for rel in ("docs/potential/list.md", "docs/potential/transfer.md",
            "docs/potential/track-c.md", "docs/call/add-contact.md"):
    hits = FORB.findall(ALLOW.sub(" ", Path(rel).read_text(encoding="utf-8")))
    print(rel, "->", sorted(set(hits)) or "CLEAN")
PY
```

Expected: every line prints `CLEAN`.

- [ ] **Step 9: Commit**

```bash
git add tests/libs/docs/test_docs_flat_clean.py \
        docs/potential/list.md docs/potential/transfer.md docs/potential/track-c.md \
        docs/call/add-contact.md docs/potential/system/transfer.md
git commit -m "docs: maximally-strict drift-lock on manager specs; clean 4 cheap files

- strict no-tech-content test (snake_case/call/CamelCase/dotted/path/fenced-lang)
  with _ALLOW for product tokens (WhatsApp/WebApp/wa.me/t.me); auto-discovers files
- shrinking _KNOWN_DIRTY baseline = {main-card, terminal, track-b} (content-phase split)
- transfer.md: move Event section -> new system/transfer.md (dual-spec pair); clean edit_message
- list.md / track-c.md / add-contact.md: drop code idents + doc-link filenames

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 6: FINAL — spec-sync + integrity verification

**Files:** none changed unless an integrity check fails.

This phase ships NO manager-facing bot-behaviour change, so no manager feature spec needs a behavioural rewrite. The spec-sync duty here is: (a) verify the relocation produced a valid dual-spec pair where it created one (`transfer.md` + `system/transfer.md`), (b) verify the assistant prompt's file references still resolve, (c) confirm the suite is green.

- [ ] **Step 1: Assistant-prompt reference integrity**

The prompt (`docs/assistant-claude.md`) tells the assistant to read `pipeline-guide.md` by bare name. Confirm that file is still a flat manager spec (so the setup script still copies it as a rule):

Run: `test -f docs/potential/pipeline-guide.md && grep -n 'pipeline-guide.md' docs/assistant-claude.md`
Expected: file exists AND the reference line prints — reference is valid. (This is WHY the `${proj}-` prefix is deferred: prefixing would rename the rule to `potential-pipeline-guide.md` and break this bare reference.)

- [ ] **Step 2: Dual-spec pair check (transfer)**

Run: `test -f docs/potential/transfer.md && test -f docs/potential/system/transfer.md && echo OK`
Expected: `OK` — manager spec + system spec both present.

- [ ] **Step 3: Default suite green**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: PASS (includes the 3 new drift-lock test modules under `tests/libs/`).

- [ ] **Step 4: Confirm no bot-code / governance files were touched**

Run: `git diff --stat main..HEAD -- ':(exclude)docs/**' ':(exclude)tests/**' ':(exclude)scripts/**'`
Expected: empty — only `docs/`, `tests/`, `scripts/` changed. No `*.py` app code, no `CLAUDE.md`, no `.claude/**`.

- [ ] **Step 5: Backlog note**

This phase has NO row in `.claude/rules/development-plan.md` backlog (it was scoped via the design doc + memory, not the table). Per CLAUDE.md, completed phases live in `git log` + `docs/plans/`. **Nothing to delete.** Do NOT add then remove a row — leave the backlog untouched.

- [ ] **Step 6: Handoff message**

Output the post-work handoff (next: `/clear` → post-work `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`).

---

## Self-Review

**Spec coverage (design §):**
- §3/§5 structure & relocation → Tasks 1, 4 (move-lock test + git mv).
- §6 script fixes (both scripts, atomic with moves) → Task 4.
- §7.1 flat-clean → Task 5 (no-tech-markers + ratchet); §7.2 setup_qa no-system-leak + CLAUDE.md source → Task 2; §7.3 normalizer finds its 5 files → Task 3.
- §8 risks: project-prefix DEFERRED (documented, Task 6 Step 1 proves why); name-collision N/A with single project; idempotent-deploy atomicity → Task 4 one-commit.
- Dual-spec law → Task 5 (`transfer.md` + `system/transfer.md` pair) + Task 6 verification.
- §11 out-of-scope (main-card split, prompt expansion, call/ad_telegram glob) → explicitly excluded; `main-card.md` + `terminal.md` + `track-b.md` parked in `_KNOWN_DIRTY` with a shrink-only ratchet.

**Placeholder scan:** none — every test, script, and edit shows full content.

**Type/name consistency:** `_ROOT = parents[3]` used identically in all 4 test modules (each is 3 levels under repo root). `_KNOWN_DIRTY`, `_FORBIDDEN`, `_ALLOW`, `_hits`, `_flat_md_files`, `_run_in_sandbox` referenced consistently. Script var names (`QA_DIR`, `NORM_DIR`, `PROJECT_ROOT`) unchanged from originals.

**Strictness vs. false positives (verified empirically during planning):** the strict regex flags ANY snake_case / call / CamelCase / dotted / path / fenced-lang token. The only legitimate manager-facing tokens it would otherwise catch are product names/links (`WhatsApp`, `WebApp`, `wa.me`, `t.me`), handled by `_ALLOW`. A planning scan confirmed the 5 already-clean flat files (`llm-normalization`, `pipeline-guide`, `track-a`, `track-d`, `ad-intake`) score 0, and the 4 cleaned files score 0 after the Task 5 edits — so the test goes green without weakening the rule. New markers can still be added if a future leak slips through a gap (e.g. an ALL-CAPS identifier).
