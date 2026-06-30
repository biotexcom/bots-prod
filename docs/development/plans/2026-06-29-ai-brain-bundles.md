# ai/ brain bundles — Implementation Plan (repo restructure phase 4)

> **For the executor:** this is the Execute stage of the dev cycle. Follow
> `.claude/rules/process.md` → invoke `dev-execute` and obey it. TDD every task;
> commit each green task (pre-authorized). Subagents are FORBIDDEN for the work.
> **Do NOT deploy** (owner ask required). Steps use `- [ ]` for tracking.

**Goal:** Give every LLM **brain** one repo-root home `ai/` (sibling to `libs/`/`apps/`),
and switch the engine from filesystem auto-load (per-bundle `.git` + 3 build scripts +
4 gitignored bundles) to explicit prompt injection — **pure relocation + engine wiring,
no brain CONTENT change** except one owner-sanctioned routing-block edit in the qa brain.

**Architecture:** One engine class (`ClaudeProcessManager`) gains brain-source parameters;
`_build_options` injects `system_prompt` from the brain files + `setting_sources=[]`
(file isolation) + `plugins` (qa skills only) + `disallowed_tools` (per-surface deny,
replacing each bundle's `settings.json`). Brain markdown moves `docs/** → ai/**` via
`git mv`; the qa manager specs STAY canonical in `docs/<proj>/*.md` and `ai/` gets
committed verbatim copies (drift-locked equal). The 3 setup scripts + Dockerfile build
step + per-bundle `.git` all disappear.

**Tech Stack:** Python 3.13, `claude_agent_sdk` 0.2.95 (installed; verified against its
source, not docs), Dishka DI, pytest-asyncio (auto mode), Docker.

---

## Global Constraints (every task inherits these)

- **NO brain CONTENT change.** The ONLY allowed content edit is the owner-sanctioned
  MINIMAL rewrite of the `## Knowledge = Skills` routing block in
  `ai/surfaces/qa-assistant/CLAUDE.md` (Task 6) — drop the `specs-index` step + update
  skill-name examples to the plugin namespace. Everything else moves byte-for-byte.
- **`docs/<proj>/*.md` (31 manager specs) STAY canonical** in `docs/` (the spec-sync
  pair's flat half, drift-locked English-only). `ai/surfaces/qa-assistant/<proj>/skills/
  <feature>/SKILL.md` are committed VERBATIM copies; a new drift-lock asserts equality.
- **`setting_sources=[]` everywhere** (nothing implicit from disk). The bot's own
  `/app/CLAUDE.md` must never leak into a brain (today the per-bundle `.git` boundary
  prevents this; after the move there is no boundary, so `[]` is mandatory).
- **Per-surface deny lists reproduced programmatically** (`disallowed_tools`), exactly
  matching each deleted `settings.json`:
  - potential-normalizer / qa / lab-operator → `Edit, Write, Bash, NotebookEdit, Read`
  - document-reader → `Edit, Write, Bash, NotebookEdit` (Read ALLOWED — SDK vision).
- **Concurrency cap unchanged** (`DEFAULT_CONCURRENCY == 2`); pools unchanged.
- **Full suite**: `pytest tests/` (cross-cutting). Quick loop: `pytest tests/call_bot
  tests/libs tests/potential` (~15s). Lint: `/lint`.
- **mypy --strict, ruff** clean on touched files; no `Any`, no bare generics.
- **REPO_ROOT** for in-repo `ai/` paths = `Path(__file__).resolve().parents[2]` from
  `libs/core/config.py` (= repo root in dev `/root/clinic-bot`, prod `/app`). Do NOT use
  the existing `BASE_DIR` (it resolves to `libs/` post-reorg — see Clarify Log Q7).

---

## Context briefing

**Read first:** the design `docs/development/plans/2026-06-29-ai-brain-bundles-design.md`;
the hand-off `docs/development/handoff/ai-brain-bundles.md`; `CLAUDE.md` `## Spec sync`;
`.claude/rules/dependency-injection.md`. Skim the engine: `libs/llm/engine/
claude_process_manager.py`, `libs/llm/engine/normalizer_surface.py`.

**The four surfaces today** (all load the brain from `cwd` via the CLI's default
setting-sources; SDK passes `--system-prompt ""`):

| Surface | Manager (provider) | cwd setting | tools | model | memory | built by |
|---|---|---|---|---|---|---|
| potential-normalizer | `NormalizerProcessManager` + `TreatmentNormalizerProcessManager` (`potential/providers/normalizer.py`) | `potential_normalizer_project_path` | `""` | opus | on (`norm`) | `setup_potential_normalizer.sh` |
| qa-assistant | `ClaudeProcessManager` (`qa/providers/qa_provider.py`) | `qa_project_path` | `"Skill"`, `max_turns=None` | opus | on (`qa`) | `setup_qa_assistant.sh` |
| document-reader | `ClaudeProcessManager` (`libs/providers/claude_pools.py`) | `document_reader_project_path` | `"default"` | opus | off, lab pool | `setup_surface.sh document_reader` |
| lab-operator | `ClaudeProcessManager` (`lab/providers/intake.py`) | `lab_operator_project_path` | `""` | opus | off, lab_operator pool | `setup_surface.sh lab_operator` |

**Verified SDK mechanics (read from installed `claude_agent_sdk` 0.2.95 source,
`_internal/transport/subprocess_cli.py`):**
- `setting_sources=None` (today) → CLI default `["user","project"]`; brain loads from the
  bundle dir, bounded by the bundle's own `.git`. `setting_sources=[]` → `--setting-sources=`
  (empty) → loads NOTHING from disk.
- `system_prompt: str` → `--system-prompt <str>` (REPLACES the default prompt).
  `system_prompt={"type":"preset","preset":"claude_code","append":<str>}` → keeps the
  default Claude-Code prompt + appends. (Both forms available — see Task 0 / Q2.)
- `skills="all"` → adds the `Skill` tool. `plugins=[{"type":"local","path":root}]` →
  `--plugin-dir root`; skills under `root/skills/<feature>/SKILL.md` auto-namespaced by
  plugin. `disallowed_tools` → `--disallowedTools`.

### §2 Skill audit trail (MANDATORY)

**Always-read (read in full this session):**
- `python-idioms` — READ. New Python (`_read_brain` file IO, `SurfaceConfig` fields, path
  building): EAFP file read, `pathlib`, frozen dataclass + `tuple` (immutable) defaults,
  guard clauses.
- `error-handling-patterns` — READ. `_read_brain` must FAIL LOUD on a missing brain file
  (`raise … from e`, no silent empty prompt); mirrors the providers' existing fail-loud on
  empty path.
- `structured-logging` — READ. This phase adds NO new user flow → NO new behavioural-capture
  events. The engine already emits `claude_process_started/finished`; brain assembly is
  startup-time config. Only requirement: the missing-brain failure raises (visible), never
  swallowed.
- `python-testing-strategies` — READ. TDD per task. Project uses pytest-asyncio **auto**
  mode (per `.claude/rules/testing.md`) — NO `@pytest.mark.asyncio` needed (skill says
  strict; project rule overrides). AAA, mock at boundary, `capture_logs` for log asserts,
  `tmp_path` for brain-dir fixtures.
- `docker-patterns` — READ. Dockerfile `ENV` + removing RUN lines. NOTE: `.dockerignore`'s
  `*.md` is ROOT-ONLY (Docker `*` does not cross `/`), so the `ai/` tree is NOT excluded — it
  reaches the build context by default; no `!ai` re-include is needed (verified Q8).

**Skipped (proof):**
- `python-layered-architecture` — SKIP: no new module/layer/service; in-place edits to the
  existing engine + DI providers; `ai/` is data (markdown), not code.
- `python-design-patterns` — SKIP: no new abstraction/hierarchy; `SurfaceConfig` is an
  existing frozen dataclass gaining fields.
- `async-python-patterns` — SKIP: no new async; the brain read is SYNC at startup-time
  manager construction (cached on the instance), not in any async hot path; no
  TaskGroup/cancellation change.
- `telegram-features` — SKIP: no aiogram handler/keyboard/FSM/webhook.
- `postgres-patterns` / `redis-patterns` — SKIP: no SQL/migration; session store untouched.
- `fastapi-patterns` — SKIP: no API route.
- `test-quality` — SKIP: parity tests are exact-string equality over thin assembly (its
  "when NOT" excludes thin logic).
- `python-performance` — SKIP: brain read cached once at construction, not a hot path.
- `docker-networking-images` — SKIP: no networking/compose-service change.
- `context7` — the only external lib is `claude_agent_sdk`; its CURRENT API was verified by
  reading the INSTALLED 0.2.95 source directly (stronger than context7, which lags releases).

### Out of scope (do NOT touch)
`docs/` inversion to `system/<proj>/`; re-homing spec guidance into `dev-*`/`specs.md`;
the `others/` catch-all; `doctor-operator`; SELFOPT; ANY brain CONTENT / report / MCP-tool
change beyond the sanctioned qa routing-block edit; deploying; the `BASE_DIR` latent quirk
(Q7 — flag only).

---

## Norms & Safeguards
- Each task leaves `pytest tests/call_bot tests/libs tests/potential` green; the final task
  runs full `pytest tests/`.
- Relocations use `git mv` (history preserved). The brain markdown is identical pre/post —
  Task 9 proves it with `/prove-pure-move` + a content grep.
- `brain_dir=None` (default) preserves today's behaviour exactly — existing managers stay
  green until each provider is flipped, so tasks land incrementally.
- Editing `CLAUDE.md` is allowed ONLY in Task 8, ONLY the ASSISTANT-DELIVERY mechanics
  wording (owner-authorized restructure). Editing `ai/surfaces/qa-assistant/CLAUDE.md`
  routing block is allowed ONLY in Task 6 (owner Variant 1).

---

## Clarify Log (every ambiguity → resolution; nothing open)

- **Q1 qa delivery collision** (the qa brain hard-codes `specs-index` + hyphen skill names;
  the design deletes `specs-index` + renamespaces to `<proj>:<feature>` plugins → breaks
  the brain, but editing the brain is "no content change") → **RESOLVED by owner (Variant 1,
  2026-06-30):** move qa fully into per-project plugins AND apply a MINIMAL edit to ONLY the
  `## Knowledge = Skills` routing block of the qa brain. See memory
  `project-ai-brain-bundles-qa-brain-edit`.
- **Q2 system-prompt mode (replace vs preset+append)** — `system_prompt: str` REPLACES the
  default Claude-Code prompt; today the bundles ran WITH the default CC prompt + CLAUDE.md.
  The design sketches the bare-`str` (replace) form. **RESOLVED:** implement the design's
  bare-`str` form, but Task 0 (LAB spike) verifies at runtime that qa still routes and
  document-reader still reads files; if degraded, pass `system_prompt_mode="append"` to the
  manager (the constructor param from T1; for the config-driven surfaces, thread it through
  `SurfaceConfig` + `build_*_config` the same way as `common`). Pin whichever via the parity
  unit test.
- **Q3 normalizer rule order** — today's 7 rules auto-load in the CLI's order (most likely
  alphabetical of the verbose `potential-normalizer-*` names); the design renames to
  `1-formatting … 7-treatment` (the setup-script's `cp` authoring order:
  formatting→glossary→examples→actions→reason-quality→pipeline-knowledge→treatment).
  **RESOLVED:** use the design's `1-…7-` order (deterministic via `sorted()`, the explicit
  approved-design instruction); Task 0 dumps today's effective order to confirm parity; if
  materially different, renumber to match. Flag in hand-off.
- **Q4 per-surface permissions** — each bundle's `settings.json` deny list → programmatic
  `disallowed_tools` (Global Constraints). Faithful per-surface reproduction.
- **Q5 config paths** — drop the env dependency: the 4 `*_project_path` settings DEFAULT to
  `REPO_ROOT / ai/...` (ai/ is now tracked in-repo at a fixed location); env override kept.
- **Q6 auto-memory** — `setting_sources=[]` does NOT block `~/.claude.json` / auto-memory;
  set `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` in the bot process env (Dockerfile ENV). Only
  matters at real CLI runtime (tests mock the SDK).
- **Q7 (latent, NOT fixed)** — `BASE_DIR` in `libs/core/config.py` resolves to `libs/`
  post-reorg, so `BASE_DIR/.env` is wrong; prod/tests work via `os.environ`/conftest
  pre-load. Out of scope — flag to owner. This plan uses `REPO_ROOT = parents[2]` instead.
- **Q8 test repoints the design undercounted** — moving brain sources OUT of `docs/` also
  breaks `test_docs_system_structure.py` (normalizer + assistant-claude asserts) and
  `test_no_trainee_in_skill_sources.py` (assistant-claude path); and
  `test_dockerignore_skill_projects.py` parses `SKILL_PROJECTS` from the deleted
  `setup_qa_assistant.sh`. All handled in Tasks 4/5/6/7. NOTE on `.dockerignore`: `*.md` and
  `docs` are ROOT-/dir-scoped and do NOT match `ai/**`, so `ai/` ships by default — no `!ai`
  needed; the `.dockerignore` edits are pure cleanup of now-dead bundle ignores + `!docs`
  re-includes.

---

## File map

**Engine / DI (modify):**
- `libs/llm/engine/claude_process_manager.py` — constructor + `__slots__` + `_build_options`
  + new `_read_brain`.
- `libs/llm/engine/normalizer_surface.py` — `SurfaceConfig` fields + `build_*_config`.
- `libs/providers/claude_pools.py` — document-reader provider passes brain-source args.
- `potential/providers/normalizer.py` — both normalizer providers pass brain-source args.
- `qa/providers/qa_provider.py` — qa provider passes brain-source args + `skills_roots`.
- `lab/providers/intake.py` — lab-operator provider passes brain-source args.
- `libs/core/config.py` — `REPO_ROOT` + ai/ default paths + `ai_root` property.

**Brain markdown (git mv docs→ai, except qa specs = copy):** per design §4 move table.

**Delete:** `scripts/setup_qa_assistant.sh`, `scripts/setup_potential_normalizer.sh`,
`scripts/setup_surface.sh`; `tests/libs/scripts/test_setup_qa_assistant.py`,
`tests/libs/scripts/test_setup_potential_normalizer.py`; the 2 Dockerfile RUN lines.

**Config (modify):** `deployment/Dockerfile`, `.dockerignore`, `.gitignore`, `.env.test`,
`CLAUDE.md` (ASSISTANT-DELIVERY wording only).

**Tests (modify):** `tests/libs/llm/engine/test_claude_process_manager.py`,
`tests/libs/llm/engine/test_normalizer_surface.py`, `tests/libs/docs/
test_docs_system_structure.py`, `tests/libs/docs/test_no_trainee_in_skill_sources.py`,
`tests/libs/docs/test_dockerignore_skill_projects.py`.
**Tests (new):** `tests/libs/llm/engine/test_brain_assembly.py` (T1),
`tests/libs/core/test_config_ai_paths.py` (T3),
`tests/potential/providers/test_normalizer_brain.py` (T4),
`tests/libs/providers/test_document_reader_brain.py` (T5),
`tests/libs/docs/test_qa_skills_mirror_docs.py` (T6). The `ai/` tree-structure assertions live
in `test_docs_system_structure.py` (T4/T5/T6) + the dockerignore lock (T7) — there is NO
separate `tests/libs/ai/` module.

---

## Task graph (dependency order)

`T0` spike (LAB, informs T6/Q2/Q3) · `T1` engine core · `T2` SurfaceConfig · `T3` config
paths · `T4` relocate potential-normalizer · `T5` relocate lab-operator + document-reader +
common · `T6` relocate qa · `T7` Docker/ignore/env · `T8` CLAUDE.md wording · `T9` final
verification. T1→T2→T3 before T4/T5/T6; T4/T5/T6 sequential (shared config); T7 after T4-T6;
T9 last.

---

### Task 0: LAB runtime spike (verify SDK mechanics on the real CLI)

**Why:** Three runtime facts need the real CLI (auth) — defer per design §6. Runs on the LAB
box (`ssh selfopt-lab`), NOT in CI. Produces facts T6/Q2/Q3 consume. No production code.

**Files:** none committed (a throwaway probe). Record findings in the hand-off.

- [ ] **Step 1:** On LAB, build a throwaway plugin tree:
  `mktemp -d` → `<tmp>/qa-assistant/CLAUDE.md` (one line), `<tmp>/qa-assistant/call/skills/
  disposition/SKILL.md` with frontmatter `name: disposition`.
- [ ] **Step 2:** CONSTRAINT BACKGROUND: the docs frontmatter `name:` is LOCKED to
  `<proj>-<stem>` by the existing drift-lock `test_docs_flat_clean.py::test_flat_specs_have_skill_frontmatter`,
  and the committed copies keep it byte-for-byte (the equality drift-lock forbids changing
  it). So the only thing T6 controls is the skill FOLDER name. Build the throwaway tree TWO
  ways under plugin root `<tmp>/qa-assistant/call` and probe each with
  `options=ClaudeAgentOptions(setting_sources=[], system_prompt="<brain>",
  plugins=[{"type":"local","path":"<tmp>/qa-assistant/call"}], skills="all",
  allowed_tools=["Skill"])` (trivial prompt; capture the `SystemMessage(subtype="init")`
  available-skills list):
  - **(A)** folder `skills/call-disposition/` + frontmatter `name: call-disposition` (folder
    == name).
  - **(B)** folder `skills/disposition/` + frontmatter `name: call-disposition` (folder ≠ name).
  **Record:** (i) does (B) load at all, or does the SDK/CLI require folder == `name:`? (ii) the
  EXACT reference string a caller uses for the loaded skill (bare `call-disposition`?
  `call:call-disposition`? `call:disposition`?). T6 will pick the folder convention that loads
  (default to (A) `<proj>-<stem>` folders, which always satisfy a folder==name rule) and use
  the exact reference string in the brain edit. Only raise to the owner if NEITHER (A) nor (B)
  resolves skills under per-project plugins.
- [ ] **Step 3 (Q2):** Run the EXISTING potential-normalizer bundle once with today's wiring
  and once with `setting_sources=[], system_prompt=<concatenated brain>`; eyeball that the
  bare-`str` form still produces a sane normalization (no missing tool/preset behaviour). For
  qa + document-reader specifically confirm the Skill tool fires and a file Read works under
  bare-`str`. If EITHER degrades → record "use preset+append".
- [ ] **Step 4 (Q3):** Dump today's effective normalizer prompt (run the current bundle, log
  the assembled rules order if observable) OR accept the design's `1-7` order if not
  observable; record the decision.
- [ ] **Step 5:** Write the three findings (namespace string, prompt mode, rule order) into
  `docs/development/handoff/ai-brain-bundles.md` under a `## Task 0 spike findings` heading.
  No commit of code; the hand-off update commits with the phase.

**Definition of Done:** hand-off records (a) the EXACT discovered skill-name pattern (folder
vs frontmatter, with prefix) + that skills resolve at all, (b) prompt-mode decision (bare-str
vs preset+append), (c) rule-order decision. Only STOP/raise to owner if skills do not resolve
under per-project plugins at all (would invalidate the qa delivery approach).

---

### Task 1: Engine — brain-source params + `_read_brain` + `_build_options` injection

**Files:**
- Modify: `libs/llm/engine/claude_process_manager.py`
- Test: `tests/libs/llm/engine/test_brain_assembly.py` (new),
  `tests/libs/llm/engine/test_claude_process_manager.py` (extend)

**Interfaces:**
- Produces: `ClaudeProcessManager.__init__(..., brain_dir: str | None = None,
  common: tuple[str, ...] = (), skills_roots: tuple[str, ...] = (),
  disallowed_tools: tuple[str, ...] = (), system_prompt_mode: Literal["replace","append"] =
  "replace")`. New private `_read_brain(brain_dir: str, common: tuple[str, ...]) -> str`
  returning `CLAUDE.md` + each `sorted(.claude/rules/*.md)` + each common fragment, joined by
  `"\n\n"`. When `brain_dir is None`, `_build_options` behaves exactly as today.

- [ ] **Step 1: Write the failing test** (`tests/libs/llm/engine/test_brain_assembly.py`):

```python
from __future__ import annotations

from pathlib import Path

import pytest

from libs.llm.engine.claude_process_manager import ClaudeProcessManager, _read_brain


def _make_brain(root: Path) -> str:
    (root / ".claude" / "rules").mkdir(parents=True)
    (root / "CLAUDE.md").write_text("ROLE", encoding="utf-8")
    (root / ".claude" / "rules" / "2-b.md").write_text("BBB", encoding="utf-8")
    (root / ".claude" / "rules" / "1-a.md").write_text("AAA", encoding="utf-8")
    return str(root)


def test_read_brain_orders_claude_then_sorted_rules_then_common(tmp_path: Path) -> None:
    brain = _make_brain(tmp_path / "surface")
    common = tmp_path / "common.md"
    common.write_text("COMMON", encoding="utf-8")
    assembled = _read_brain(brain, (str(common),))
    assert assembled == "ROLE\n\nAAA\n\nBBB\n\nCOMMON"


def test_read_brain_missing_claude_raises(tmp_path: Path) -> None:
    (tmp_path / ".claude" / "rules").mkdir(parents=True)
    with pytest.raises(FileNotFoundError):
        _read_brain(str(tmp_path), ())
```

- [ ] **Step 2: Run → FAIL** `pytest tests/libs/llm/engine/test_brain_assembly.py -v`
  → Expected: `ImportError`/`AttributeError` (`_read_brain` not defined).

- [ ] **Step 3: Implement** in `claude_process_manager.py`. Add the module-level helper and
  extend the constructor + `__slots__` + `_build_options`:

```python
def _read_brain(brain_dir: str, common: tuple[str, ...]) -> str:
    base = Path(brain_dir)
    parts = [(base / "CLAUDE.md").read_text(encoding="utf-8")]  # FileNotFoundError = fail loud
    rules_dir = base / ".claude" / "rules"
    if rules_dir.is_dir():
        parts.extend(
            p.read_text(encoding="utf-8") for p in sorted(rules_dir.glob("*.md"))
        )
    parts.extend(Path(c).read_text(encoding="utf-8") for c in common)
    return "\n\n".join(parts)
```

Constructor: add `brain_dir`, `common`, `skills_roots`, `disallowed_tools`,
`system_prompt_mode` params (defaults as above); add ALL SIX new attrs to `__slots__` —
`_brain_dir`, `_common`, `_skills_roots`, `_disallowed`, `_system_prompt`,
`_system_prompt_mode` (omitting `_system_prompt_mode` raises `AttributeError` under
`__slots__` when it is assigned); in `__init__` compute
`self._system_prompt = _read_brain(brain_dir, common) if brain_dir is not None else None`
and store `self._system_prompt_mode = system_prompt_mode`. In `_build_options` — placed AFTER
the existing computation of `store`, `mcp_servers`, and `allowed_tools` (the brain branch
reuses all three) — when `self._system_prompt is not None`:

```python
if self._system_prompt is not None:
    sp: str | SystemPromptPreset = (
        self._system_prompt
        if self._system_prompt_mode == "replace"
        else {"type": "preset", "preset": "claude_code", "append": self._system_prompt}
    )
    return ClaudeAgentOptions(
        model=self._model,
        cwd=self._cwd,
        max_turns=self._max_turns,
        tools=_map_tools(self._tools),
        system_prompt=sp,
        setting_sources=[],
        plugins=[{"type": "local", "path": r} for r in self._skills_roots],
        skills="all" if self._skills_roots else None,
        allowed_tools=allowed_tools,
        disallowed_tools=list(self._disallowed),
        mcp_servers=mcp_servers,
        session_store=store,
        resume=resume,
        max_buffer_size=_MAX_BUFFER_SIZE,
    )
# else: existing return block UNCHANGED (brain_dir=None → today's behaviour)
```

Import `SystemPromptPreset` from `claude_agent_sdk.types` under `TYPE_CHECKING` (it is a
`TypedDict`); the runtime value is a plain dict literal.

- [ ] **Step 4: Run → PASS** `pytest tests/libs/llm/engine/test_brain_assembly.py -v`.

- [ ] **Step 5: Add option-injection tests** to `test_claude_process_manager.py` (extend the
  existing `_fake_query`/`_collect` harness):

```python
async def test_brain_dir_injects_system_prompt_and_isolation(tmp_path) -> None:
    (tmp_path / ".claude" / "rules").mkdir(parents=True)
    (tmp_path / "CLAUDE.md").write_text("ROLE", encoding="utf-8")
    fake, cap = _fake_query([_result()])
    mgr = ClaudeProcessManager(
        cwd=str(tmp_path), brain_dir=str(tmp_path),
        disallowed_tools=("Edit", "Write", "Bash", "NotebookEdit", "Read"),
    )
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        await _collect(mgr)
    opts = cap["options"]
    assert opts.system_prompt == "ROLE"
    assert opts.setting_sources == []
    assert opts.plugins == []
    assert opts.skills is None
    assert opts.disallowed_tools == ["Edit", "Write", "Bash", "NotebookEdit", "Read"]


async def test_skills_roots_set_plugins_and_skills_all(tmp_path) -> None:
    (tmp_path / "CLAUDE.md").write_text("ROLE", encoding="utf-8")
    fake, cap = _fake_query([_result()])
    mgr = ClaudeProcessManager(
        cwd=str(tmp_path), brain_dir=str(tmp_path), tools="Skill",
        skills_roots=("/ai/qa/call", "/ai/qa/potential"),
    )
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        await _collect(mgr)
    opts = cap["options"]
    assert opts.plugins == [
        {"type": "local", "path": "/ai/qa/call"},
        {"type": "local", "path": "/ai/qa/potential"},
    ]
    assert opts.skills == "all"


async def test_no_brain_dir_keeps_legacy_options(tmp_path) -> None:
    fake, cap = _fake_query([_result()])
    mgr = ClaudeProcessManager(cwd="/x")  # brain_dir=None
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        await _collect(mgr)
    assert cap["options"].system_prompt is None
    assert cap["options"].setting_sources is None


async def test_append_mode_wraps_brain_in_claude_code_preset(tmp_path) -> None:
    (tmp_path / "CLAUDE.md").write_text("ROLE", encoding="utf-8")
    fake, cap = _fake_query([_result()])
    mgr = ClaudeProcessManager(
        cwd=str(tmp_path), brain_dir=str(tmp_path), system_prompt_mode="append"
    )
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        await _collect(mgr)
    assert cap["options"].system_prompt == {
        "type": "preset", "preset": "claude_code", "append": "ROLE"
    }
```

- [ ] **Step 6: Run → PASS** `pytest tests/libs/llm/engine/test_claude_process_manager.py -v`
  (all existing tests + the 4 new ones green; `brain_dir=None` path unchanged).

- [ ] **Step 7: Commit**
```bash
git add libs/llm/engine/claude_process_manager.py tests/libs/llm/engine/test_brain_assembly.py tests/libs/llm/engine/test_claude_process_manager.py
git commit -m "feat(engine): brain-source injection (system_prompt + setting_sources=[] + plugins)"
```

**DoD:** with `brain_dir` set, options carry `system_prompt` (assembled), `setting_sources=[]`,
`plugins`/`skills`, `disallowed_tools`; with `brain_dir=None`, options are byte-identical to
today. Missing `CLAUDE.md` raises `FileNotFoundError`. **Risk/rollback:** isolated new branch;
revert the commit restores prior engine.

---

### Task 2: `SurfaceConfig` — brain-source fields + `build_*_config`

**Files:**
- Modify: `libs/llm/engine/normalizer_surface.py`
- Test: `tests/libs/llm/engine/test_normalizer_surface.py` (update)

**Interfaces:**
- Produces: `SurfaceConfig` with `brain_dir: str` (renamed from `bundle_dir`),
  `common: tuple[str, ...] = ()`, `skills_roots: tuple[str, ...] = ()`,
  `disallowed_tools: tuple[str, ...] = ()`. `build_document_reader_config(*, brain_dir,
  lab_pool)` sets `disallowed_tools=("Edit","Write","Bash","NotebookEdit")`.
  `build_lab_operator_config(*, brain_dir, operator_pool, messaging_path: str = "")` sets
  `common=(messaging_path,) if messaging_path else ()`,
  `disallowed_tools=("Edit","Write","Bash","NotebookEdit","Read")`.

> **Ordering invariant:** this task is PURELY structural — it renames the field and adds
> SurfaceConfig fields/`build_*_config` params, but does NOT yet point any manager at an
> `ai/` `brain_dir` (those files don't exist until T5/T6). Each surface's provider brain-flip
> co-locates with its file move (T4 normalizer, T5 doc-reader+lab-operator, T6 qa) so a
> provider is never pointed at a missing brain. Here, consumers only swap `cfg.bundle_dir`→
> `cfg.brain_dir` and keep their managers on the legacy path (`brain_dir` NOT passed).

- [ ] **Step 1: Update the failing tests** in `test_normalizer_surface.py`: rename every
  `bundle_dir=`→`brain_dir=` and `cfg.bundle_dir`→`cfg.brain_dir`; add asserts:

```python
def test_document_reader_config_denies_write_tools() -> None:
    lab = ClaudePool("lab", asyncio.Semaphore(2))
    cfg = build_document_reader_config(brain_dir="/srv/dr", lab_pool=lab)
    assert cfg.disallowed_tools == ("Edit", "Write", "Bash", "NotebookEdit")  # Read allowed
    assert cfg.common == ()


def test_lab_operator_config_folds_messaging_and_denies_read() -> None:
    from libs.llm.engine.claude_pool import LabOperatorPool
    from libs.llm.engine.normalizer_surface import build_lab_operator_config
    cfg = build_lab_operator_config(
        brain_dir="/x",
        operator_pool=LabOperatorPool("lab_operator", asyncio.Semaphore(2)),
        messaging_path="/ai/common/rules/messaging.md",
    )
    assert cfg.common == ("/ai/common/rules/messaging.md",)
    assert "Read" in cfg.disallowed_tools
```

- [ ] **Step 2: Run → FAIL** `pytest tests/libs/llm/engine/test_normalizer_surface.py -v`.
- [ ] **Step 3: Implement** the field rename + new fields in `SurfaceConfig`; update both
  `build_*_config` signatures/bodies (keep `surface`, `output_language`, `tools`, `pool`,
  `memory`, `model` exactly as today).
- [ ] **Step 4: Run → PASS** `pytest tests/libs/llm/engine/test_normalizer_surface.py -v`.
- [ ] **Step 5: Compile-fix the two surface CONSUMERS (no brain-flip yet)** — in
  `libs/providers/claude_pools.py` and `lab/providers/intake.py` change every `cfg.bundle_dir`
  → `cfg.brain_dir` and the `build_document_reader_config(bundle_dir=…)` /
  `build_lab_operator_config(bundle_dir=…)` calls to `brain_dir=…`. Do NOT pass `brain_dir`/
  `common`/`disallowed_tools` to the managers yet — leave them exactly as today (legacy
  `brain_dir=None` path). The brain-flip for these two surfaces happens in T5, after their
  `ai/` files exist.
- [ ] **Step 6: Run → PASS** `pytest tests/libs/llm/engine tests/libs/providers tests/lab -v`
  (managers still legacy → all green; only the field name changed).
- [ ] **Step 7: Commit**
```bash
git add libs/llm/engine/normalizer_surface.py libs/providers/claude_pools.py lab/providers/intake.py tests/libs/llm/engine/test_normalizer_surface.py
git commit -m "refactor(engine): SurfaceConfig brain_dir + common + disallowed_tools"
```

**DoD:** `SurfaceConfig` exposes `brain_dir`/`common`/`skills_roots`/`disallowed_tools`;
`build_*_config` set the per-surface deny lists; consumers compile. **Rollback:** revert commit.

---

### Task 3: `config.py` — `REPO_ROOT` + ai/ default paths + `ai_root`

**Files:**
- Modify: `libs/core/config.py`, `.env.test`
- Test: `tests/libs/core/test_config_ai_paths.py` (new; if `tests/libs/core/` does not exist,
  create it WITH an empty `tests/libs/core/__init__.py` to match the package layout of
  sibling test dirs)

**Interfaces:**
- Produces: module constant `REPO_ROOT = Path(__file__).resolve().parents[2]`; the 4
  `*_project_path` fields default to `str(REPO_ROOT / "ai/...")`; property
  `Settings.ai_root -> Path` = `REPO_ROOT / "ai"`.

- [ ] **Step 1: Write the failing test** (`tests/libs/core/test_config_ai_paths.py`):

```python
from pathlib import Path

from libs.core.config import REPO_ROOT, get_settings


def test_repo_root_is_repository_root() -> None:
    assert (REPO_ROOT / "CLAUDE.md").is_file()
    assert (REPO_ROOT / "libs").is_dir()


def test_brain_paths_default_into_ai_tree() -> None:
    get_settings.cache_clear()
    s = get_settings()
    assert s.qa_project_path.endswith("ai/surfaces/qa-assistant")
    assert s.potential_normalizer_project_path.endswith("ai/surfaces/potential-normalizer")
    assert s.document_reader_project_path.endswith("ai/mcp/document-reader")
    assert s.lab_operator_project_path.endswith("ai/surfaces/lab-operator")
    assert s.ai_root == REPO_ROOT / "ai"
```

- [ ] **Step 2: Run → FAIL** `pytest tests/libs/core/test_config_ai_paths.py -v`
  (no `REPO_ROOT`; defaults still `""`). NOTE: `.env.test` currently SETS
  `QA_PROJECT_PATH`/`POTENTIAL_NORMALIZER_PROJECT_PATH` (overriding defaults) — Step 3 removes
  those two lines so the new defaults apply in tests.
- [ ] **Step 3: Implement.** In `config.py` add after `BASE_DIR`:
  `REPO_ROOT = Path(__file__).resolve().parents[2]`. Change the 4 field defaults to
  `= str(REPO_ROOT / "ai/surfaces/potential-normalizer")` etc. (document-reader →
  `ai/mcp/document-reader`). Add:
```python
    @property
    def ai_root(self) -> Path:
        return REPO_ROOT / "ai"
```
  In `.env.test` DELETE the two lines `QA_PROJECT_PATH=…` and
  `POTENTIAL_NORMALIZER_PROJECT_PATH=…` (so the in-repo ai/ defaults apply).
- [ ] **Step 4: Run → PASS** `pytest tests/libs/core/test_config_ai_paths.py -v`.
- [ ] **Step 5: Run → PASS** `pytest tests/call_bot tests/libs tests/potential -q`
  (settings still load; no other test asserts the old paths).
- [ ] **Step 6: Commit**
```bash
git add libs/core/config.py .env.test tests/libs/core/test_config_ai_paths.py
git commit -m "feat(config): REPO_ROOT + in-repo ai/ brain path defaults"
```

**DoD:** brains resolve from in-repo `ai/` with no env var; env override still honored.
**Rollback:** revert; restore the two `.env.test` lines.

---

### Task 4: Relocate potential-normalizer brain → `ai/surfaces/potential-normalizer/`

**Files:**
- `git mv` 8 files (rename rules `1-…7-`); Modify `potential/providers/normalizer.py`,
  `tests/libs/docs/test_docs_system_structure.py`; Delete
  `scripts/setup_potential_normalizer.sh`, `tests/libs/scripts/test_setup_potential_normalizer.py`.
- Test: extend the normalizer provider test (see Step 5).

- [ ] **Step 1:** Create the tree + `git mv` (preserves history):
```bash
mkdir -p ai/surfaces/potential-normalizer/.claude/rules
git mv docs/potential/system/normalizer/potential-normalizer-claude.md   ai/surfaces/potential-normalizer/CLAUDE.md
git mv docs/potential/system/normalizer/potential-normalizer-formatting.md ai/surfaces/potential-normalizer/.claude/rules/1-formatting.md
git mv docs/potential/system/normalizer/potential-normalizer-glossary.md   ai/surfaces/potential-normalizer/.claude/rules/2-glossary.md
git mv docs/potential/system/normalizer/potential-normalizer-examples.md   ai/surfaces/potential-normalizer/.claude/rules/3-examples.md
git mv docs/potential/system/normalizer/potential-normalizer-actions.md    ai/surfaces/potential-normalizer/.claude/rules/4-actions.md
git mv docs/potential/system/normalizer/reason-quality.md      ai/surfaces/potential-normalizer/.claude/rules/5-reason-quality.md
git mv docs/potential/system/normalizer/pipeline-knowledge.md  ai/surfaces/potential-normalizer/.claude/rules/6-pipeline-knowledge.md
git mv docs/potential/system/normalizer/treatment.md           ai/surfaces/potential-normalizer/.claude/rules/7-treatment.md
```
- [ ] **Step 2: Update the structure drift-lock** — in `test_docs_system_structure.py` DELETE
  `test_normalizer_prompt_files_relocated()` (its files no longer live in `docs/`) and add:
```python
def test_normalizer_brain_relocated_to_ai() -> None:
    ai = _ROOT / "ai" / "surfaces" / "potential-normalizer"
    assert (ai / "CLAUDE.md").is_file()
    assert {p.name for p in (ai / ".claude" / "rules").glob("*.md")} == {
        "1-formatting.md", "2-glossary.md", "3-examples.md", "4-actions.md",
        "5-reason-quality.md", "6-pipeline-knowledge.md", "7-treatment.md",
    }
    norm = _DOCS / "potential" / "system" / "normalizer"
    assert not (norm / "potential-normalizer-claude.md").exists()
```
  (`_ROOT` already exists in that test module.)
- [ ] **Step 3: Repoint the providers** in `potential/providers/normalizer.py` — for BOTH
  `NormalizerProvider` and `TreatmentNormalizerProvider`, change the manager construction to:
```python
        mgr = NormalizerProcessManager(
            cwd=settings.potential_normalizer_project_path,
            brain_dir=settings.potential_normalizer_project_path,
            disallowed_tools=("Edit", "Write", "Bash", "NotebookEdit", "Read"),
            model=MODEL_OPUS,
            session_store=RedisSessionStore(r, surface="norm"),
        )
```
- [ ] **Step 3b (Execute divergence, plan undercounted — added 2026-06-30):** TWO more
  drift-locks read the normalizer brain by its OLD path (Q8 missed both):
  (i) `tests/potential/flows/test_advisor_wiring_drift.py` hard-codes
  `_RULES_TABLE = Path("docs/potential/system/normalizer/potential-normalizer-actions.md")`
  → repoint to `Path("ai/surfaces/potential-normalizer/.claude/rules/4-actions.md")`.
  (ii) `tests/potential/test_normalizer_prompt_no_confirm_line.py` reads the stale gitignored
  BUILT bundle `parents[2] / "potential-normalizer"` (`.claude/rules/potential-normalizer-
  formatting.md` / `-examples.md`) — it was silently FALSE-GREEN on stale build output. Repoint
  `_ROOT` to `parents[2] / "ai" / "surfaces" / "potential-normalizer"` and the rule files to
  `1-formatting.md` / `3-examples.md` so it guards the real brain. Both are pure path repoints;
  files are byte-identical (git mv), assertions unchanged.
- [ ] **Step 4: Delete the dead script + its test:**
```bash
git rm scripts/setup_potential_normalizer.sh tests/libs/scripts/test_setup_potential_normalizer.py
```
- [ ] **Step 5: Add a provider parity test** (`tests/potential/providers/test_normalizer_brain.py`,
  new): resolve `NormalizerProvider` against a real `Settings` (in-repo ai/ default) +
  `FakeRedis`, assert the manager's assembled `system_prompt` starts with the brain's H1 and
  `setting_sources=[]`:
```python
from fakeredis.aioredis import FakeRedis

from libs.core.config import get_settings
from libs.llm.engine.claude_process_manager import _read_brain
from potential.providers.normalizer import NormalizerProcessManager


def test_normalizer_brain_assembles_from_ai_tree() -> None:
    get_settings.cache_clear()
    s = get_settings()
    assembled = _read_brain(s.potential_normalizer_project_path, ())
    assert assembled.lstrip().startswith("#")  # the brain's H1 role header
    assert "1-formatting" not in assembled  # content, not filenames
```
- [ ] **Step 6: Run → PASS**
  `pytest tests/potential tests/libs/docs/test_docs_system_structure.py -q`.
- [ ] **Step 7: Commit**
```bash
git add -A
git commit -m "refactor(ai): relocate potential-normalizer brain to ai/, drop its build script"
```

**DoD:** the normalizer brain lives in `ai/surfaces/potential-normalizer/` (7 numbered rules);
both providers inject it; the script + script test are gone; structure lock green.
**Rollback:** `git revert` restores docs/ location + script.

---

### Task 5: Relocate lab-operator + document-reader + common fragments → `ai/`

**Files:**
- `git mv` 4 files; Modify `lab/providers/intake.py`, `libs/providers/claude_pools.py`;
  Delete `scripts/setup_surface.sh`.
- Test: extend `tests/libs/llm/engine/test_normalizer_surface.py` / provider tests; structure
  lock add.

- [ ] **Step 1: `git mv`:**
```bash
mkdir -p ai/surfaces/lab-operator ai/mcp/document-reader ai/common/rules
git mv docs/lab/system/normalizer/lab-operator.md   ai/surfaces/lab-operator/CLAUDE.md
git mv docs/libs/vision/document-reader.md           ai/mcp/document-reader/CLAUDE.md
git mv docs/libs/normalizer/messaging.md             ai/common/rules/messaging.md
git mv docs/libs/normalizer/purchase-control.md      ai/common/rules/purchase-control.md
```
- [ ] **Step 2: Finalize the provider wiring** now that `ai_root` exists (Task 3).
  `lab/providers/intake.py`: pass `messaging_path=str(settings.ai_root / "common/rules/
  messaging.md")` into `build_lab_operator_config`, and build the manager with
  `brain_dir=cfg.brain_dir, common=cfg.common, disallowed_tools=cfg.disallowed_tools`.
  `libs/providers/claude_pools.py`: build the document-reader manager with
  `brain_dir=cfg.brain_dir, common=cfg.common, disallowed_tools=cfg.disallowed_tools`
  (and keep `tools=cfg.tools` = `"default"`).
- [ ] **Step 2b (Execute divergence, plan undercounted — added 2026-06-30):** two opt-in
  `@pytest.mark.vision` tests (`tests/lab/test_vision_bank.py`,
  `tests/lab/test_video_vision_bank.py`) construct the document-reader manager INLINE with the
  old `build_document_reader_config(bundle_dir=…)` + `cfg.bundle_dir` + legacy manager wiring.
  They skipped pre-T3 (empty path) so T2 didn't catch them; T3's non-empty default unskips them
  under `-m vision`. Repoint both to `brain_dir=…`/`cfg.brain_dir` AND mirror the new provider
  wiring (`brain_dir=cfg.brain_dir, common=cfg.common, disallowed_tools=cfg.disallowed_tools`)
  so `-m vision` exercises the shipped configuration. (Default runs exclude `vision`/`video`.)
  Also `tests/libs/providers/test_claude_pools.py`'s `settings` fixture set a FAKE
  `DOCUMENT_READER_PROJECT_PATH=/srv/document-reader`; the provider now reads the brain at
  construction (brain-flip), so point the fixture at a real tmp brain dir with a `CLAUDE.md`.
- [ ] **Step 3: Delete the script:** `git rm scripts/setup_surface.sh`.
- [ ] **Step 4: Add structure + parity tests** to `test_docs_system_structure.py`:
```python
def test_lab_and_vision_brains_relocated_to_ai() -> None:
    assert (_ROOT / "ai" / "surfaces" / "lab-operator" / "CLAUDE.md").is_file()
    assert (_ROOT / "ai" / "mcp" / "document-reader" / "CLAUDE.md").is_file()
    assert (_ROOT / "ai" / "common" / "rules" / "messaging.md").is_file()
    assert (_ROOT / "ai" / "common" / "rules" / "purchase-control.md").is_file()
    assert not (_DOCS / "libs" / "vision" / "document-reader.md").exists()
    assert not (_DOCS / "libs" / "normalizer" / "messaging.md").exists()
```
  And add a focused provider parity test `tests/libs/providers/test_document_reader_brain.py`
  (new) that resolves the document-reader manager from the real in-repo ai/ default and asserts
  its assembled prompt + deny list:
```python
from libs.core.config import get_settings
from libs.llm.engine.claude_process_manager import _read_brain


def test_document_reader_brain_assembles_and_denies_writes() -> None:
    get_settings.cache_clear()
    s = get_settings()
    assert _read_brain(s.document_reader_project_path, ()).lstrip().startswith("#")
```
  (the deny list itself is already pinned by `test_document_reader_config_denies_write_tools`
  in Task 2; do NOT depend on grepping an unknown existing test).
- [ ] **Step 5: Run → PASS**
  `pytest tests/lab tests/libs/llm tests/libs/providers tests/libs/docs -q`.
- [ ] **Step 6: Commit**
```bash
git add -A
git commit -m "refactor(ai): relocate lab-operator + document-reader + common fragments to ai/"
```

**DoD:** lab-operator/document-reader/common live in `ai/`; providers inject them with the
right deny lists + lab-operator's `messaging.md` common fragment; `setup_surface.sh` gone.
**Rollback:** `git revert`.

---

### Task 6: Relocate qa — brain (git mv + sanctioned edit) + committed skill copies

**Files:**
- `git mv` `docs/qa/system/assistant-claude.md` → `ai/surfaces/qa-assistant/CLAUDE.md`;
  COPY 31 specs → `ai/surfaces/qa-assistant/<proj>/skills/<feature>/SKILL.md`;
  Modify `qa/providers/qa_provider.py`, `tests/libs/docs/test_docs_system_structure.py`,
  `tests/libs/docs/test_no_trainee_in_skill_sources.py`; Delete `scripts/setup_qa_assistant.sh`,
  `tests/libs/scripts/test_setup_qa_assistant.py`; ADD `tests/libs/docs/test_qa_skills_mirror_docs.py`.

- [ ] **Step 1: Move the brain:** `git mv docs/qa/system/assistant-claude.md
  ai/surfaces/qa-assistant/CLAUDE.md`.
- [ ] **Step 2: Apply the OWNER-SANCTIONED minimal routing edit** (Variant 1) to ONLY the
  `## Knowledge = Skills` block of `ai/surfaces/qa-assistant/CLAUDE.md`. Use the EXACT reference
  string Task 0 reported. With `<proj>-<stem>` folders + the locked `name: <proj>-<stem>`
  frontmatter, the most likely form is `<proj>:<proj>-<stem>` (e.g. `call:call-disposition`);
  if Task 0 reported a bare `call-disposition` or `call:disposition`, substitute that form
  consistently in EVERY example below. Replace the numbered list so it no longer references
  `specs-index`:
```text
## Knowledge = Skills (open them on demand)

ALL of your knowledge lives in Skills, never in your memory. For ANY question, on ANY topic:
1. Find the topic skill that matches the question (its description says when to use it).
2. Open that one topic skill by name (e.g. `call:call-disposition`, `potential:potential-track-b`,
   `ad_telegram:ad_telegram-ad-intake`, `webapp:webapp-edit-form`).
3. Answer strictly from that skill's content.

Do NOT answer from memory — always open the matching skill first. Each area has a big-picture
overview skill to start from when the question is general: `call:call-obzvon-guide` for Calling,
`potential:potential-pipeline-guide` for Potential.
```
  (Substitute the exact Task-0 form if it differs.) Change NOTHING else in the file (verify
  with `git diff` that only this block moved).
- [ ] **Step 3: Materialize the committed skill copies** (one-time, from the canonical docs/
  specs which STAY). Folder name = `<proj>-<stem>` (matches the LOCKED frontmatter `name:` so
  it satisfies a folder==name rule — see T0; if T0 proved folder `<stem>` also loads, either is
  fine but use `<proj>-<stem>` for safety/consistency with the drift-lock below):
```bash
for proj in call potential qa webapp ad_telegram lab; do
  for f in docs/$proj/*.md; do
    stem="$(basename "$f" .md)"
    mkdir -p "ai/surfaces/qa-assistant/$proj/skills/$proj-$stem"
    cp "$f" "ai/surfaces/qa-assistant/$proj/skills/$proj-$stem/SKILL.md"
  done
done
git add ai/surfaces/qa-assistant
```
- [ ] **Step 4: Write the equality drift-lock** (`tests/libs/docs/test_qa_skills_mirror_docs.py`):

```python
from __future__ import annotations

from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
_DOCS = _ROOT / "docs"
_QA = _ROOT / "ai" / "surfaces" / "qa-assistant"
QA_SKILL_PROJECTS = ("call", "potential", "qa", "webapp", "ad_telegram", "lab")


def _docs_specs(proj: str) -> set[str]:
    return {p.stem for p in (_DOCS / proj).glob("*.md")}


def test_every_docs_spec_has_a_verbatim_committed_skill_copy() -> None:
    for proj in QA_SKILL_PROJECTS:
        for stem in _docs_specs(proj):
            skill = _QA / proj / "skills" / f"{proj}-{stem}" / "SKILL.md"
            assert skill.is_file(), f"missing committed skill copy for {proj}-{stem}"
            assert skill.read_text(encoding="utf-8") == (
                _DOCS / proj / f"{stem}.md"
            ).read_text(encoding="utf-8"), f"{proj}-{stem} skill drifted from docs spec"


def test_no_extra_skill_dirs_beyond_docs_specs() -> None:
    for proj in QA_SKILL_PROJECTS:
        committed = {p.name for p in (_QA / proj / "skills").iterdir() if p.is_dir()}
        expected = {f"{proj}-{stem}" for stem in _docs_specs(proj)}
        assert committed == expected, (
            f"{proj} skill set drifted: {committed ^ expected}"
        )
```

- [ ] **Step 5: Repoint `qa/providers/qa_provider.py`:**
```python
        brain_dir = settings.qa_project_path
        skills_roots = tuple(
            f"{brain_dir}/{proj}"
            for proj in ("call", "potential", "qa", "webapp", "ad_telegram", "lab")
        )
        return ClaudeProcessManager(
            cwd=brain_dir,
            brain_dir=brain_dir,
            skills_roots=skills_roots,
            disallowed_tools=("Edit", "Write", "Bash", "NotebookEdit", "Read"),
            max_turns=None,
            tools="Skill",
            model=MODEL_OPUS,
            session_store=RedisSessionStore(r, surface="qa"),
        )
```
- [ ] **Step 6: Update the two affected docs locks.** In `test_docs_system_structure.py`
  replace `test_assistant_prompt_in_qa_system()` body to assert the brain moved:
```python
def test_assistant_prompt_relocated_to_ai() -> None:
    assert (_ROOT / "ai" / "surfaces" / "qa-assistant" / "CLAUDE.md").is_file()
    assert not (_DOCS / "qa" / "system" / "assistant-claude.md").exists()
```
  In `test_no_trainee_in_skill_sources.py` change the assistant-brain path (line 19) from
  `_ROOT / "docs" / "qa" / "system" / "assistant-claude.md"` to
  `_ROOT / "ai" / "surfaces" / "qa-assistant" / "CLAUDE.md"`.
- [ ] **Step 7: Delete the dead script + its test:**
  `git rm scripts/setup_qa_assistant.sh tests/libs/scripts/test_setup_qa_assistant.py`.
  NOTE (Execute reorder 2026-06-30): deleting `setup_qa_assistant.sh` ALSO breaks
  `tests/libs/docs/test_dockerignore_skill_projects.py` (it parses `SKILL_PROJECTS` from the
  script), so its rewrite (T7 Step 4) was PULLED EARLIER into this task to keep T6 green. T7
  Step 4 is then a no-op confirmation.
- [ ] **Step 7b (Execute divergence, plan undercounted — added 2026-06-30):** more qa-side
  tests read the brain by its old path / construct the provider with a fake settings (the
  brain-flip now reads the brain at construction):
  (i) `tests/qa/test_assistant_brain.py` + `tests/qa/test_assistant_brain_drift.py` → repoint
  `_BRAIN` from `docs/qa/system/assistant-claude.md` to `ai/surfaces/qa-assistant/CLAUDE.md`
  (content asserts — `potential_counts`, roster/`not found`, four topics, no-Cyrillic, refusal —
  all survive the routing-block edit).
  (ii) `tests/qa/providers/test_qa_provider_model.py` passed `MagicMock()` settings → now
  `_read_brain(MagicMock)` raises; switch to real `get_settings()` (ai/ default brain exists).
  (iii) `tests/qa/services/test_qa_process_manager.py` — freshen the stale `specs-index` comment.
- [ ] **Step 8: Add a qa parity test** to `test_claude_process_manager.py` or a qa provider
  test: resolve `QAProvider.process_manager` against real settings + `FakeRedis`; with a fake
  query assert `options.plugins` has 6 entries ending `/call`…/`/lab`, `options.skills=="all"`,
  `options.tools==["Skill"]`, `options.disallowed_tools` includes `"Read"`.
- [ ] **Step 9: Run → PASS**
  `pytest tests/qa tests/libs/docs tests/libs/llm -q`.
- [ ] **Step 10: Commit**
```bash
git add -A
git commit -m "refactor(ai): move qa brain to ai/ + committed skill copies (per-project plugins); drop generator"
```

**DoD:** qa brain in `ai/`, routing block uses plugin namespace (only block changed); 31
verbatim skill copies committed + equality-locked; provider injects 6 plugin roots; generator
script + its test gone; docs locks updated. **Rollback:** `git revert` (docs specs untouched).

---

### Task 7: Dockerfile + `.dockerignore` + `.gitignore` + dockerignore lock

**Files:** Modify `deployment/Dockerfile`, `.dockerignore`, `.gitignore`,
`tests/libs/docs/test_dockerignore_skill_projects.py`.

- [ ] **Step 1: Dockerfile** — DELETE the two lines `RUN bash scripts/setup_qa_assistant.sh`
  and `RUN bash scripts/setup_potential_normalizer.sh`; ADD in the runtime stage (near
  `ENV CLAUDE_CONFIG_DIR`): `ENV CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`.
- [ ] **Step 2: `.dockerignore` (cleanup only — `ai/` already ships).** `ai/**` is matched by
  NO ignore pattern (`*.md` is root-only; `docs` is the docs dir), so `ai/` reaches the build
  context by default — do NOT add `!ai`. Remove the now-dead lines: the bundle ignores
  `qa-assistant` + `potential-normalizer` (root dirs gone), and the `!docs/<proj>` + `!scripts`
  re-includes + their comments (no build step reads `docs/` or `scripts/` any more). Keep
  `docs` + `*.md` ignored.
> **Execute reorder (2026-06-30):** Step 3 below was PULLED EARLIER — done as its own commit
> BEFORE T6, because the `.gitignore` `qa-assistant/` pattern would block `git add` of T6's 31
> NEW skill-copy files (git mv tracks renames regardless of ignore, but `git add` of new files
> under an ignored dir is refused). The 4 bundle lines were removed before T6; this step is a
> no-op confirmation at T7.
- [ ] **Step 3: `.gitignore`** — delete the 4 lines `qa-assistant/`, `potential-normalizer/`,
  `document-reader/`, `lab-operator/` (the bundles are gone; `ai/` is tracked). After this,
  `git status` may show the 4 stale untracked root bundle dirs on dev boxes — leave them
  untracked/local (a dev/LAB cleanup, noted in the hand-off; not committed).
- [ ] **Step 4: Replace the dockerignore drift-lock** — `test_dockerignore_skill_projects.py`
  parses `SKILL_PROJECTS` from the now-deleted `setup_qa_assistant.sh`. Rewrite it to lock the
  new invariant: `ai/` reaches the build context.

```python
"""Drift-lock: the ai/ brain tree ships in the Docker build context (no ignore
pattern matches it) and carries all four surface brains."""
from __future__ import annotations

from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]


def test_ai_tree_not_ignored_by_dockerignore() -> None:
    lines = [ln.strip() for ln in (_ROOT / ".dockerignore").read_text().splitlines()]
    assert "ai" not in lines and "ai/" not in lines, "ai/ must reach the build context"


def test_ai_tree_has_the_four_surfaces() -> None:
    ai = _ROOT / "ai"
    for rel in (
        "surfaces/potential-normalizer/CLAUDE.md",
        "surfaces/lab-operator/CLAUDE.md",
        "surfaces/qa-assistant/CLAUDE.md",
        "mcp/document-reader/CLAUDE.md",
    ):
        assert (ai / rel).is_file(), f"missing {rel}"
```

- [ ] **Step 5: Run → PASS** `pytest tests/libs/docs -q`.
- [ ] **Step 6: Build sanity (no deploy)** — `docker build -f deployment/Dockerfile -t ai-brains-check .`
  must succeed (the removed RUN lines no longer run; `ai/` present). If Docker is unavailable
  on the box, SKIP with a note in the hand-off and rely on the dockerignore lock.
- [ ] **Step 7: Commit**
```bash
git add deployment/Dockerfile .dockerignore .gitignore tests/libs/docs/test_dockerignore_skill_projects.py
git commit -m "build(ai): drop build-step scripts, ship ai/ into image, disable CLI auto-memory"
```

**DoD:** image builds with no setup scripts; `ai/` reaches the image; auto-memory disabled;
`.gitignore` no longer ignores the brains. **Rollback:** revert commit.

---

### Task 8: `CLAUDE.md` — update ASSISTANT-DELIVERY mechanics wording (KEEP spec rules)

**Files:** Modify `CLAUDE.md` (line 40 block only).

**Guardrail:** owner-authorized restructure edit. KEEP `## Spec sync`, `SPEC SYNC`, and
`ENGLISH SKILLS`. Touch ONLY the `ASSISTANT DELIVERY = Skills` bullet's MECHANICS wording.

- [ ] **Step 1:** Rewrite the `**ASSISTANT DELIVERY = Skills, not rules**` bullet so it
  describes the `ai/` loader instead of `setup_qa_assistant.sh`. New wording (keep it one
  bullet, same place):
```text
- **ASSISTANT DELIVERY = Skills, not rules**: the in-bot assistant receives ONLY the flat
  manager specs, delivered as Claude Code Skills. Each `docs/<project>/<feature>.md` has a
  committed verbatim copy at `ai/surfaces/qa-assistant/<project>/skills/<feature>/SKILL.md`
  (one folder per project = one local plugin, loaded via the SDK `plugins` option and
  auto-namespaced `<project>:<feature>`); the engine injects the assistant brain
  (`ai/surfaces/qa-assistant/CLAUDE.md`) as `system_prompt` with `setting_sources=[]`.
  `docs/<project>/system/**` is NEVER shipped. A drift-lock
  (`tests/libs/docs/test_qa_skills_mirror_docs.py`) asserts each committed skill copy is
  byte-identical to its `docs/` spec, so the canonical spec stays the single source of truth.
  Per-surface permissions are programmatic (`disallowed_tools` = `Edit, Write, Bash,
  NotebookEdit, Read`). Progressive disclosure: only skill descriptions load at session start;
  a spec body loads only when its topic is asked.
```
- [ ] **Step 2: Run → PASS** `pytest tests/libs/docs -q` (the English-only / one-string locks
  over `docs/` are unaffected; this only changed CLAUDE.md prose).
- [ ] **Step 3: Commit**
```bash
git add CLAUDE.md
git commit -m "docs(CLAUDE): point ASSISTANT-DELIVERY mechanics at the ai/ loader (keep spec rules)"
```

**DoD:** the bullet describes the `ai/` loader + the equality drift-lock; SPEC SYNC + ENGLISH
SKILLS unchanged. **Rollback:** revert commit.

---

### Task 9: Final verification — no content change + full suite + pure-move proof

**Files:** none (verification + the 1 backlog citation).

- [ ] **Step 1: Update the backlog citation** — in `docs/development/backlog.md` MED-TREAT
  row, change `docs/libs/normalizer/purchase-control.md` →
  `ai/common/rules/purchase-control.md`.
- [ ] **Step 2: Prove the relocations are pure** — run `/prove-pure-move` over the brain
  files moved in Tasks 4/5/6 (the 8 normalizer files, lab-operator, document-reader, the 2
  common fragments, the qa brain). Expected: zero line-multiset delta (the qa brain shows ONLY
  the sanctioned routing-block delta — note it explicitly as the one allowed change).
- [ ] **Step 3: Confirm no other brain content changed** —
  `git diff <phase-base>..HEAD -- ai/ | grep '^[-+]' | grep -v '^[-+][-+]'` and eyeball that
  every `+`/`-` is a `git mv` rename, a rule renumber, the qa routing block, or the 31 copied
  skills (additions only). No edits inside any brain body.
- [ ] **Step 4: Full suite** — `pytest tests/` → all green.
- [ ] **Step 5: Lint/types** — `/lint` → clean on every touched file.
- [ ] **Step 6: Spec-sync FINAL task** (per CLAUDE.md `## Spec sync`): this phase ships no
  feature behaviour, so there is no manager/system pair to finalize beyond the wording in
  Task 8 — confirm `docs/<proj>/*.md` are byte-unchanged (the equality lock proves it).
- [ ] **Step 7: Commit** (if Step 1 changed the backlog):
```bash
git add docs/development/backlog.md
git commit -m "docs(backlog): repoint MED-TREAT purchase-control citation to ai/"
```

**DoD:** full `pytest tests/` green; `/lint` clean; `/prove-pure-move` shows only the
sanctioned qa-routing delta + renames; no brain body edited.

---

## Deploy notes (owner, AT DEPLOY TIME — NOT executed this phase)

This phase ships no deploy. When ai/ is eventually deployed, the owner must do these on the
server (none is a code task here):
- **Clear/repoint the prod `.env` `*_PROJECT_PATH` vars** — `QA_PROJECT_PATH`,
  `POTENTIAL_NORMALIZER_PROJECT_PATH`, `DOCUMENT_READER_PROJECT_PATH`,
  `LAB_OPERATOR_PROJECT_PATH`. If left set to the old bundle paths they OVERRIDE the new in-repo
  `ai/` defaults and point at now-deleted bundles → the provider's fail-loud (or `_read_brain`
  `FileNotFoundError`) crashes the surface. Either unset them (use the in-repo defaults) or
  repoint them to the `ai/` paths.
- **`CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`** is added to the Dockerfile (T7); confirm it is present
  in the running container env after deploy.
- **Delete the stale root bundle dirs** (`qa-assistant/`, `potential-normalizer/`,
  `document-reader/`, `lab-operator/`) left on LAB/prod by the old build — harmless leftovers,
  but the deploy no longer creates or refreshes them.
- The image now ships the brains as committed `ai/**`; no build-step scripts run.

## Spec-coverage map (design requirement → task)

| Design / constraint | Task |
|---|---|
| `ai/{common,surfaces,mcp}` tree, brains moved per §4 | T4, T5, T6 |
| Engine `system_prompt` + `setting_sources=[]` + plugins (§5) | T1 |
| `SurfaceConfig` brain_dir/common/skills_roots/disallowed (§5) | T2 |
| Programmatic per-surface permissions (§5) | T1 (impl), T2/T4/T5/T6 (values) |
| `libs/config.py` → ai/ paths (§5/§8) | T3 |
| qa per-project plugins, `<proj>:<feature>`, no specs-index (§2) | T6 (+T0 verify) |
| qa brain routing-block edit (owner Variant 1) | T6 |
| docs/<proj>/*.md stay canonical + equality drift-lock (§7) | T6 |
| Delete 3 scripts + their tests | T4, T5, T6 |
| Dockerfile RUN lines removed; `CLAUDE_CODE_DISABLE_AUTO_MEMORY` (§8/§9) | T7 |
| `.gitignore` drop 4 bundles; `.env.test` repoint (§8) | T3, T7 |
| `.dockerignore` ships ai/ (Q8) | T7 |
| CLAUDE.md ASSISTANT-DELIVERY wording only (§7) | T8 |
| Per-surface prompt+tools parity (§9/§10) | T1, T4, T5, T6 |
| Normalizer rule order preserved (§9) | T0 (verify) + T4 (1-7) |
| LAB plugin-namespace + prompt-mode spike (§6) | T0 |
| No brain CONTENT changed (§10) | T9 |
| Backlog purchase-control citation (§4) | T9 |
| `test_docs_system_structure` / `test_no_trainee` repoint (Q8) | T4, T5, T6 |

No orphan requirement; no orphan task.

---

## Suggested skill/rule improvements (for the owner — propose, do not apply)
- `BASE_DIR` in `libs/core/config.py` resolves to `libs/` post-reorg, so `env_file=BASE_DIR/
  ".env"` points at a non-existent `libs/.env` (prod/tests work only because env comes from
  `os.environ`/conftest). Likely wants `parents[2]`. Out of scope here — flag for a fix.
- The design under-enumerated test repoints (Q8); a future design checklist could include
  "grep tests for every moved path" before sign-off.
