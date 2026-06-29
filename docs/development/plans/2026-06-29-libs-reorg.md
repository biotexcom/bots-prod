# libs/ Reorganization (layout A) — Implementation Plan

> **For agentic workers:** this plan is executed by the **`dev-execute`** stage in a fresh
> `/clear`'d **main-context** session (project rule: subagents are FORBIDDEN for Execute work —
> `.claude/rules/process.md` "Hard boundaries"). Do NOT use `subagent-driven-development`.
> Steps use checkbox (`- [ ]`) syntax for tracking; tick each as you complete it.

**Goal:** Move `libs/` into pragmatic layout **A** (`core/` · `topics/` · `llm/{engine,mcp}` ·
`reporting/`; dissolve `common/`, `services/`, `excel/` and the 6 homeless root modules) with
**ZERO behaviour change** — a pure refactor-move verified by the existing test suite staying green.

**Architecture:** Mechanical relocation only. Each batch moves one old-path group, rewrites every
import site repo-wide (no compat shims / re-exports — YAGNI), mirror-moves its tests, re-points any
genuine drift-lock, and gates on a green suite + `grep == 0` for the old path. `core/` lands FIRST
because every other group may import it and nothing in `libs/` may import back into `core/`
(one-way dependency direction → no import cycles). Final batch deletes the emptied packages and
updates the 4 rule files that cite old paths.

**Tech Stack:** Python 3.13, `uv`, `pytest` (`-n auto`), `mypy`, `ruff`, `git mv` (history-preserving),
`grep`/`sed` (mechanical import rewrite). No new dependencies.

## Global Constraints

- **ZERO behaviour change.** No module's logic, log events, error handling, or public symbols change.
  Only its import path changes. A diff that alters a line other than an `import`/path string (or a
  rule-file path citation, or an `__init__.py`) is out of scope and must be reverted.
- **No compatibility shims / re-exports** (design §1, §6). Every import site is rewritten to the new
  path. EXCEPTION: `libs/llm/mcp/__init__.py` keeps its existing public-API re-exports (it is the
  package's own API surface, relocated verbatim — not a back-compat shim), see Task 5.
- **`git mv`** for every file move (preserves history + makes the diff reviewable as a rename).
- **Dependency direction (one-way):** `core/` imports nothing else in `libs/` EXCEPT `libs.models`
  (verified leaf: `models/` imports only `models.enums`, never `core`/`i18n` — acyclic). `telegram/ ·
  topics/ · llm/ · reporting/` may import `core/` (+ `models/`, `templates/`), never the reverse.
- **Acceptance (design §10), checked at the FINAL batch:** `pytest tests/` green · `mypy` clean ·
  `ruff` clean · `python -Ic "import main"` succeeds · all drift-locks pass · `grep` for
  `libs.common` / `libs.services` / `libs.excel` (and old `libs.mcp` / root `libs.i18n` etc.) == 0.
- **Test scope is FULL `pytest tests/`** — this change is cross-cutting: import sites live in
  `call_bot/ potential/ libs/ lab/ ad_telegram/ qa/ scripts/ main.py scheduled_jobs.py` and tests in
  `tests/{call_bot,libs,potential,lab,ad_telegram,qa,mock_server}` + root `tests/test_*.py`. The
  `~15s` 3-dir default is NOT sufficient here.

---

## Skill audit trail (dev-plan §2 — MANDATORY)

Ground truth for HOW we build = the skills + the design + the actual code (never model memory).
This phase authors **zero new logic** — it relocates existing modules — so the "every new code path"
skills are SKIP with proof, not by hand-wave.

| Skill | Decision | Justification |
|---|---|---|
| `python-layered-architecture` | **READ** | Core of this phase: folder placement + import direction. Applied: `core/` as the leaf-ward base (imports only `models/`, which is a true leaf — verified `models/*` import only `models.enums`), one-way deps (`telegram/topics/llm/reporting → core`, never reverse), "no speculative/empty folders" (one module ≠ a folder), `topics/` justified by a real near-term 2nd consumer (doctor topics, per `topic_service` docstring). Drove the batch order (core first) and the cycle checks below. |
| `python-testing-strategies` | **READ** | `testing.md` #17 "tests mirror source" → every moved module's test dir moves with it; drift-locks that hardcode source paths (`test_no_project_import.py` parents-index + path string) get re-pointed, not just import-rewritten. Verification gate per batch = the existing suite (the safety net for a refactor). |
| `python-idioms` | **SKIP** | No new code authored; moves are byte-identical relocations. `ruff` (run at the final batch) confirms no idiom regression was introduced by a stray edit. |
| `error-handling-patterns` | **SKIP** | No new `try/except`, no new raise/return path, no new outbound I/O. Existing error handling relocates verbatim (Global Constraint: zero behaviour change). |
| `structured-logging` | **SKIP** | `logging.md` 100%-capture applies to NEW/changed code paths. No code path changes — every `structlog` event moves with its module unchanged. Behaviour-capture drift-lock (`test_behaviour_capture.py`) is re-checked green at the final batch. |
| `test-quality` | **SKIP** | Its own "when NOT" excludes no-new-logic refactors; no business logic added. |
| `async-python-patterns` | **SKIP** | No new TaskGroup / background / cancellation; `topic_service`'s existing async logic relocates unchanged. |
| `telegram-features` | **SKIP** | No handler/keyboard/FSM/webhook behaviour change; `telegram/` helpers relocate unchanged. |
| `postgres-patterns` · `redis-patterns` · `fastapi-patterns` | **SKIP** | No SQL/migration, no Redis-state change, no api/route change — those packages either don't move or move verbatim. |
| `python-performance` | **SKIP** | No hot-path logic touched; import paths have no runtime cost. |
| `docker-patterns` · `docker-networking-images` | **SKIP** | No deploy/compose change; `libs/` is in-image either way. |
| `context7` | **SKIP** | No library named/added; no external API surface touched. |
| `tighten-types` / `try-except` | **N/A at Plan** | Execute-time audit skills; nothing new to tighten (no new code). |

---

## Norms & Safeguards

### The canonical move recipe (referenced by every batch — DRY)

To move module `libs/<OLD>/<mod>.py` → `libs/<NEW>/<mod>.py` with zero misses:

```bash
# 1. Relocate the source (history-preserving).
git mv libs/<OLD>/<mod>.py libs/<NEW>/<mod>.py

# 2a. Rewrite the DOTTED-PATH form everywhere:  libs.<OLD>.<mod>  →  libs.<NEW>.<mod>
#     (\b word-boundaries prevent libs.config matching libs.configX)
grep -rlZ --include='*.py' 'libs\.<OLD>\.<mod>\b' . | grep -vz __pycache__ \
  | xargs -0 sed -i -E 's/\blibs\.<OLD>\.<mod>\b/libs.<NEW>.<mod>/g'

# 2b. Rewrite the PACKAGE-IMPORT form where it exists:  from libs.<OLD> import <mod>  →  from libs.<NEW> import <mod>
grep -rlZ --include='*.py' "from libs\.<OLD> import <mod>\b" . | grep -vz __pycache__ \
  | xargs -0 sed -i -E "s/from libs\.<OLD> import <mod>\b/from libs.<NEW> import <mod>/g"

# 3. CONFIRM zero old references remain (must print nothing):
grep -rn --include='*.py' 'libs\.<OLD>\.<mod>\b\|from libs\.<OLD> import <mod>\b' . | grep -v __pycache__
```

For the **6 root modules** (`libs/<mod>.py`, no `<OLD>` package): the token is `libs.<mod>` →
`libs.core.<mod>`; grep confirmed **zero** `from libs import <mod>` forms exist, so only step 2a
applies (pattern `\blibs\.<mod>\b`). Verify the rename did not collide with a submodule name first
(none do: `i18n config errors logging_config lab_registry bot_info` are unique tokens).

**String-literal targets are rewritten BY THE SAME recipe — this is correct, not a bug.** The dotted
pattern is a TEXT substitution, so it also rewrites the dotted paths that live inside string literals:
`patch("libs.services.claude_process_manager.query", …)`, `monkeypatch.setattr("libs.common.timezone.business_today", …)`,
`monkeypatch.setattr("libs.common.autodelete.schedule_delete", …)`, and the logger-name in
`makeLogRecord({"name": "libs.services.claude_process_manager"})` (≈40 such sites across
`tests/libs/services/test_claude_process_manager.py`, `test_claude_runner.py`, `test_process_manager_mcp.py`,
`tests/qa/services/test_qa_process_manager.py`, `tests/libs/{common,reporting}/test_*`). These MUST be
rewritten — a stale `patch("libs.services.…")` string raises `ModuleNotFoundError` at patch time. The
per-batch `grep == 0` (step 3) finds any missed string because it searches raw text. **Do not hand-skip
or special-case them — let the recipe rewrite them.**

**Logging `module` tag is PRESERVED (verified).** `libs/logging_config.py::_module_for` maps a logger
name to `module` via `"claude" in name` (substring) — its docstring explicitly covers `libs.*.claude_*`.
So `libs.services.claude_*` (→ `assistant`) STAYS `→ assistant` as `libs.llm.engine.claude_*` (the
"claude" substring survives the path change). Non-claude moved modules (`document_reader`,
`normalizer_surface`, `redis_session_store`, all `core/`/`telegram/`/`reporting/`/`topics/` modules)
were untagged (`None`) under `libs.*` before and remain untagged under `libs.*` after. The
`test_add_module_tags_claude_substring_as_assistant` assertion (`== "assistant"`) therefore still holds
after its hardcoded string is rewritten. No `logging_config.py` edit is needed (the `libs.*` wildcard
already covers the new paths). This is the proof that the move is logging-behaviour-neutral.

### Per-batch invariants (every batch ends GREEN)

1. **Move every module in the batch** (recipe step 1) + create the destination package's
   `__init__.py` (`touch libs/<NEW>/__init__.py`) BEFORE first import resolves.
2. **Rewrite every import site** (recipe steps 2a/2b) — repo-wide, not just the 3 default test dirs.
   This includes modules still living in `common/`/`services/` that import the just-moved module
   (e.g. `report_window.py` imports `timezone` — it gets rewritten in Task 1 even though
   `report_window` itself doesn't move until Task 6).
3. **Mirror-move the tests** (`git mv tests/libs/<OLD>/test_<mod>.py tests/libs/<NEW>/...`) + create
   `tests/libs/<NEW>/__init__.py`; rewrite the tests' own imports (same recipe).
4. **Re-point any drift-lock** that hardcodes a source PATH (not just an import) — enumerated inline.
5. **VERIFY:** run `grep` (recipe step 3) for every moved module → expect empty; then
   `pytest tests/ -q` → expect GREEN (a refactor's "red" is a stray `ModuleNotFoundError`/collection
   error from a missed site — if red, find the missed import via the failing traceback, rewrite, re-run).
6. **Commit** the batch (pre-authorized — Execute checkpoint commits, `.claude/rules` git-workflow).

### TDD framing for a pure move

There is no new behaviour to test-first. The **existing suite is the test**, and the move makes it
go red (missed import → collection error) until every site is rewritten — then green. Each batch's
"write the failing test → see it fail → make it pass" maps to: *do the `git mv` (suite now red on the
old path) → run suite to confirm the red is exactly the relocated module → rewrite imports → suite
green*. Do NOT add new assertion tests for relocation; that would be testing the filesystem.

### Naming / structure norms

- Destination package names are LOCKED by the design + the owner's `topics/` decision:
  `core/ · telegram/ · topics/ · llm/engine/ · llm/mcp/ · reporting/`.
- New `__init__.py` files are EMPTY except `libs/llm/mcp/__init__.py` (keeps its re-exports, Task 5).
- `libs/telegram/__init__.py` MUST stay bare (docstring only) — adding a re-export of `topic_service`
  would not apply here (topic_service goes to `topics/`, not `telegram/`), and adding re-exports of
  the moved-in helpers (`autodelete` etc.) is forbidden (would create the `telegram↔templates` /
  `telegram↔...` package-load cycles the design warns about). Leave it as-is.

---

## Clarify log (every ambiguity → resolution; NOTHING left open)

1. **`topic_service.py` placement (design §5 OMITTED it).** `libs/services/topic_service.py` is a
   real module (forum-topic lifecycle engine, MED0) imported by `lab/` (5 files) + `scheduled_jobs.py`
   + 5 lab tests + its own test. `services/` is deleted this phase → it MUST move. The design never
   placed it. **RESOLVED by owner (2026-06-29): → `libs/topics/topic_service.py`** (its own concern
   folder; the module docstring's "lab now, doctor later, future groups" makes it a real, not
   speculative, domain). Cycle-checked: `topics/topic_service → templates.topic_group → core.i18n`
   only (no back-edge; `templates/topic_group` imports just `i18n`). Added as **Task 3**.
   `templates/topic_group.py` STAYS in `templates/` (moving it is extra churn, out of scope).
2. **`report_builder` test (design §7 says "→ tests/libs/reporting/").** There is **no**
   `test_report_builder.py` anywhere in `tests/` (grep-confirmed empty). §7 is inaccurate on this
   point → **no test to move**; `reporting/builder.py` ships without a direct unit test (pre-existing
   state, unchanged by this refactor). No action; recorded so the executor doesn't hunt for it.
3. **`CLAUDE.md:30` cites the stale path `libs.i18n._t(ru, uz)`** (becomes `libs.core.i18n` after the
   move). This phase's rule-edit authorization (hand-off LOCKED + design §8) enumerates **4 rule
   files** (`timezone.md · templates.md · testing.md · database.md`) — it does **NOT** include
   `CLAUDE.md`, which is owner-governed and READ-ONLY absent explicit per-change permission.
   **RESOLVED:** the plan does **NOT** edit `CLAUDE.md`; instead Task 7 records a hand-off **proposal**
   to the owner ("update `CLAUDE.md:30` `libs.i18n`→`libs.core.i18n`"). Propose, never apply.
   (The stale citation is documentation-only; it breaks no code.)
4. **`channel_icons.py` → `templates/` and `ad_sources.py` → `core/` (design §3 "to confirm").** The
   design's move table §5 already PLACES them there (tagged "low-stakes §3") and the hand-off LOCKED
   layout A with that table. The table is authoritative → **no further confirmation needed**; follow §5.
5. **`test_claude_pools_di.py` / `test_run_once_tool_context.py` / `test_process_manager_mcp.py`**
   (in `tests/libs/services/`, but cross-cutting). `test_claude_pools_di` imports the (unchanged)
   `libs.providers.claude_pools` provider + `libs.services.claude_pool` (→`llm/engine`). All three
   tests primarily exercise the engine modules → **mirror to `tests/libs/llm/engine/`** (Task 4).
   Their `libs.providers.*` imports stay valid (providers/ does not move).
6. **`test_country_source_drift.py`** asserts on `libs.common.phone.SUPPORTED_COUNTRIES` (NOT
   `ad_sources`). `phone` → `core/` → the test moves to `tests/libs/core/` and its import rewrites to
   `libs.core.phone` (import-only; it hardcodes no path STRING) — Task 1.
7. **Full-suite scope.** `tests/lab` (30 moved-path imports), `tests/qa`, `tests/ad_telegram`, root
   `tests/test_*.py`, and the 3 conftest files (`tests/conftest.py`, `tests/lab/services/conftest.py`,
   `tests/libs/mcp/conftest.py`) all reference moved paths → covered by the canonical recipe's
   repo-wide grep + the FULL `pytest tests/` gate.
8. **Standalone bundles** (`potential-normalizer/ document-reader/ qa-assistant/ lab-operator/
   contacts/`) import **0** moved paths (grep-confirmed) → untouched, out of scope.

> **Open items:** NONE. (Item 3 is resolved as a hand-off proposal, not an open question.)

---

## Task graph (order = dependency; `core/` first)

```
Task 1  core/        ── lands first; everything may depend on it
Task 2  telegram/    ┐
Task 3  topics/      │  each depends only on core/ (+ models/ templates/, which don't move);
Task 4  llm/engine/  │  mutually independent — but executed sequentially (each gates on a green
Task 5  llm/mcp/     │  suite; running them serially keeps every commit green & reviewable)
Task 6  reporting/   ┘
Task 7  cleanup + rule files + grep==0 acceptance   ── last
```

No `[P]` markers: although Tasks 2–6 are logically independent, each must end on a green full suite
and a clean commit, so they run one-at-a-time in the single Execute session (no parallel worktrees —
subagents/worktrees are forbidden for Execute work here).

---

### Task 1: `core/` — config · errors · i18n · logging_config · constants · timezone · phone · date_format · discovery · lab_registry · ad_sources

**Files (move):**
- `libs/config.py` → `libs/core/config.py`
- `libs/errors.py` → `libs/core/errors.py`
- `libs/i18n.py` → `libs/core/i18n.py`  *(229 import sites — the dominant rewrite)*
- `libs/logging_config.py` → `libs/core/logging_config.py`
- `libs/lab_registry.py` → `libs/core/lab_registry.py`
- `libs/common/constants.py` → `libs/core/constants.py`
- `libs/common/timezone.py` → `libs/core/timezone.py`
- `libs/common/phone.py` → `libs/core/phone.py`
- `libs/common/date_format.py` → `libs/core/date_format.py`
- `libs/common/discovery.py` → `libs/core/discovery.py`
- `libs/common/ad_sources.py` → `libs/core/ad_sources.py`

**Files (create):** `libs/core/__init__.py` (empty) · `tests/libs/core/__init__.py` (empty)

**Files (move — tests):**
- `tests/libs/common/test_constants.py` → `tests/libs/core/test_constants.py`
- `tests/libs/common/test_timezone.py` → `tests/libs/core/test_timezone.py`
- `tests/libs/common/test_phone.py` → `tests/libs/core/test_phone.py`
- `tests/libs/common/test_date_format.py` → `tests/libs/core/test_date_format.py`
- `tests/libs/common/test_discovery_async.py` → `tests/libs/core/test_discovery_async.py`
- `tests/libs/common/test_ad_sources.py` → `tests/libs/core/test_ad_sources.py`
- `tests/libs/common/test_country_source_drift.py` → `tests/libs/core/test_country_source_drift.py`

**Interfaces / intra-`core` edges to rewrite (verified):**
- `core/date_format.py` imports `from libs.common.timezone import business_today` → `from libs.core.timezone import business_today`, and `from libs.i18n import _lang_var` → `from libs.core.i18n import _lang_var`.
- `core/lab_registry.py` imports `libs.models.enums` / `libs.models.manager` — UNCHANGED (models/ doesn't move; one-way edge `core→models`, acyclic).
- `core/discovery.py` imports `from libs.middleware import ContentFilterMiddleware` under `if TYPE_CHECKING:` — UNCHANGED (middleware/ doesn't move; type-only, no runtime cycle).
- **`libs/common/report_window.py`** (NOT moving until Task 6) imports `from libs.common import timezone` → rewrite the package-form to `from libs.core import timezone` now (recipe step 2b on `timezone`).

- [ ] **Step 1: Create the package + test package**

```bash
mkdir -p libs/core tests/libs/core
touch libs/core/__init__.py tests/libs/core/__init__.py
```

- [ ] **Step 2: Move all 11 source modules + 7 test modules (`git mv`)**

```bash
cd /root/clinic-bot
for m in config errors i18n logging_config lab_registry; do git mv libs/$m.py libs/core/$m.py; done
for m in constants timezone phone date_format discovery ad_sources; do git mv libs/common/$m.py libs/core/$m.py; done
for t in constants timezone phone date_format discovery_async ad_sources country_source_drift; do git mv tests/libs/common/test_$t.py tests/libs/core/test_$t.py; done
```

- [ ] **Step 3: Run the suite to confirm the move broke imports (the "red")**

Run: `pytest tests/ -q 2>&1 | tail -20`
Expected: FAIL — collection/`ModuleNotFoundError` for `libs.config` / `libs.i18n` / `libs.common.timezone` etc. (proves the modules actually relocated).

- [ ] **Step 4: Rewrite every import site (dotted-path form) repo-wide**

```bash
cd /root/clinic-bot
for tok in config errors i18n logging_config lab_registry; do
  grep -rlZ --include='*.py' "libs\.$tok\b" . | grep -vz __pycache__ \
    | xargs -0 -r sed -i -E "s/\blibs\.$tok\b/libs.core.$tok/g"
done
for tok in constants timezone phone date_format discovery ad_sources; do
  grep -rlZ --include='*.py' "libs\.common\.$tok\b" . | grep -vz __pycache__ \
    | xargs -0 -r sed -i -E "s/\blibs\.common\.$tok\b/libs.core.$tok/g"
done
# package-import form (only report_window uses it, for timezone):
grep -rlZ --include='*.py' "from libs\.common import timezone\b" . | grep -vz __pycache__ \
  | xargs -0 -r sed -i -E "s/from libs\.common import timezone\b/from libs.core import timezone/g"
```

- [ ] **Step 5: Confirm zero old references (must print nothing)**

```bash
grep -rn --include='*.py' 'libs\.config\b\|libs\.errors\b\|libs\.i18n\b\|libs\.logging_config\b\|libs\.lab_registry\b\|libs\.common\.constants\b\|libs\.common\.timezone\b\|libs\.common\.phone\b\|libs\.common\.date_format\b\|libs\.common\.discovery\b\|libs\.common\.ad_sources\b\|from libs\.common import timezone\b' . | grep -v __pycache__
```
Expected: empty output.

- [ ] **Step 6: Run the suite (the "green") + app-wiring check**

Run: `pytest tests/ -q` → Expected: PASS (same pass count as before the phase).
Run: `python -Ic "import main"` → Expected: exit 0, no output.
(If red: the traceback names the missed import path — rewrite it with the recipe, re-run.)

- [ ] **Step 7: Commit**

```bash
git add -A
git commit -m "refactor(libs): move config/errors/i18n/logging/primitives → libs/core/ (no behaviour change)"
```

**Definition of Done:** `libs/core/` holds all 11 modules; `tests/libs/core/` holds the 7 tests;
`grep` (Step 5) is empty; `pytest tests/` green; `python -Ic "import main"` succeeds; `libs/common/`
still contains only the telegram-bound + `report_window` modules (deleted in Task 7).

**Risk / rollback:** Largest blast radius (i18n=229 sites). If the suite is red after Step 6 with a
non-import error, `git reset --hard HEAD` (un-committed) and redo — do NOT hand-patch logic.

---

### Task 2: `telegram/` — absorb bot_info + autodelete + message_tracker + schedule_delete + telegram_error_handler

**Files (move):**
- `libs/bot_info.py` → `libs/telegram/bot_info.py`
- `libs/common/autodelete.py` → `libs/telegram/autodelete.py`
- `libs/common/message_tracker.py` → `libs/telegram/message_tracker.py`
- `libs/common/schedule_delete.py` → `libs/telegram/schedule_delete.py`
- `libs/common/telegram_error_handler.py` → `libs/telegram/telegram_error_handler.py`

**Files (move — tests):**
- `tests/libs/common/test_bot_info.py` → `tests/libs/telegram/test_bot_info.py`
- `tests/libs/common/test_autodelete.py` → `tests/libs/telegram/test_autodelete.py`
- `tests/libs/common/test_message_tracker.py` → `tests/libs/telegram/test_message_tracker.py`
- `tests/libs/common/test_schedule_delete.py` → `tests/libs/telegram/test_schedule_delete.py`
- `tests/libs/common/test_telegram_error_handler.py` → `tests/libs/telegram/test_telegram_error_handler.py`

**Interfaces / intra-`telegram` edge:** `telegram/autodelete.py` imports
`from libs.common.schedule_delete import schedule_delete` → `from libs.telegram.schedule_delete import schedule_delete`
(handled by the recipe on `schedule_delete`). `libs/telegram/__init__.py` and
`tests/libs/telegram/__init__.py` already exist — do NOT recreate, do NOT add re-exports.

- [ ] **Step 1: Move sources + tests (`git mv`)**

```bash
cd /root/clinic-bot
git mv libs/bot_info.py libs/telegram/bot_info.py
for m in autodelete message_tracker schedule_delete telegram_error_handler; do git mv libs/common/$m.py libs/telegram/$m.py; done
for t in bot_info autodelete message_tracker schedule_delete telegram_error_handler; do git mv tests/libs/common/test_$t.py tests/libs/telegram/test_$t.py; done
```

- [ ] **Step 2: Run suite to confirm the red**

Run: `pytest tests/ -q 2>&1 | tail -15` → Expected: FAIL on `libs.bot_info` / `libs.common.autodelete` etc.

- [ ] **Step 3: Rewrite import sites**

```bash
cd /root/clinic-bot
# root module bot_info:
grep -rlZ --include='*.py' 'libs\.bot_info\b' . | grep -vz __pycache__ | xargs -0 -r sed -i -E 's/\blibs\.bot_info\b/libs.telegram.bot_info/g'
# common-package modules:
for tok in autodelete message_tracker schedule_delete telegram_error_handler; do
  grep -rlZ --include='*.py' "libs\.common\.$tok\b" . | grep -vz __pycache__ \
    | xargs -0 -r sed -i -E "s/\blibs\.common\.$tok\b/libs.telegram.$tok/g"
done
```

- [ ] **Step 4: Confirm zero old refs (must print nothing)**

```bash
grep -rn --include='*.py' 'libs\.bot_info\b\|libs\.common\.autodelete\b\|libs\.common\.message_tracker\b\|libs\.common\.schedule_delete\b\|libs\.common\.telegram_error_handler\b' . | grep -v __pycache__
```
Expected: empty.

- [ ] **Step 5: Run suite + wiring → green**

Run: `pytest tests/ -q` → PASS. Run: `python -Ic "import main"` → exit 0.

- [ ] **Step 6: Commit**

```bash
git add -A
git commit -m "refactor(libs): move bot_info + telegram helpers from common/ root → libs/telegram/ (no behaviour change)"
```

**Definition of Done:** the 5 modules live under `libs/telegram/`; their 5 tests under
`tests/libs/telegram/`; grep (Step 4) empty; full suite green; `libs/telegram/__init__.py` unchanged.

**Risk / rollback:** low. `git reset --hard HEAD` if red.

---

### Task 3: `topics/` — topic_service (owner-decided home)

**Files (move):**
- `libs/services/topic_service.py` → `libs/topics/topic_service.py`

**Files (create):** `libs/topics/__init__.py` (empty) · `tests/libs/topics/__init__.py` (empty)

**Files (move — tests):**
- `tests/libs/services/test_topic_service.py` → `tests/libs/topics/test_topic_service.py`

**Interfaces:** `topic_service` imports `from libs.templates.topic_group import TopicGroupTemplates`
— UNCHANGED (`templates/` doesn't move). Importers to rewrite (`libs.services.topic_service` →
`libs.topics.topic_service`): `scheduled_jobs.py` (lazy import inside a function), `lab/providers/lab.py`,
`lab/services/topic_sweep_source.py` (imports `OverdueTopic`), `lab/services/send_service.py`,
`lab/services/board_service.py`, `lab/repositories/lab_repo.py` (imports `FileRef`), and 5 lab/lib
tests. The moved test also does `import libs.services.topic_service as ts` (line ~120) and
`from libs.services.topic_service import OverdueTopic` (line ~196) — both caught by the recipe.

- [ ] **Step 1: Create package + move source + test**

```bash
cd /root/clinic-bot
mkdir -p libs/topics tests/libs/topics
touch libs/topics/__init__.py tests/libs/topics/__init__.py
git mv libs/services/topic_service.py libs/topics/topic_service.py
git mv tests/libs/services/test_topic_service.py tests/libs/topics/test_topic_service.py
```

- [ ] **Step 2: Run suite to confirm the red**

Run: `pytest tests/lab tests/libs/topics -q 2>&1 | tail -15` → Expected: FAIL on `libs.services.topic_service`.

- [ ] **Step 3: Rewrite import sites (dotted + package form)**

```bash
cd /root/clinic-bot
grep -rlZ --include='*.py' 'libs\.services\.topic_service\b' . | grep -vz __pycache__ \
  | xargs -0 -r sed -i -E 's/\blibs\.services\.topic_service\b/libs.topics.topic_service/g'
grep -rlZ --include='*.py' 'from libs\.services import topic_service\b' . | grep -vz __pycache__ \
  | xargs -0 -r sed -i -E 's/from libs\.services import topic_service\b/from libs.topics import topic_service/g'
```

- [ ] **Step 4: Confirm zero old refs (must print nothing)**

```bash
grep -rn --include='*.py' 'libs\.services\.topic_service\b\|from libs\.services import topic_service\b' . | grep -v __pycache__
```
Expected: empty.

- [ ] **Step 5: Run suite + wiring → green**

Run: `pytest tests/ -q` → PASS. Run: `python -Ic "import main"` → exit 0.

- [ ] **Step 6: Commit**

```bash
git add -A
git commit -m "refactor(libs): move topic_service → libs/topics/ (owner-decided home; no behaviour change)"
```

**Definition of Done:** `libs/topics/topic_service.py` exists; `tests/libs/topics/test_topic_service.py`
exists; grep (Step 4) empty; full suite green (incl. `tests/lab`).

**Risk / rollback:** low. `lab/` is the heaviest consumer — Step 2 targets `tests/lab` early to catch
a missed site fast. `git reset --hard HEAD` if red.

---

### Task 4: `llm/engine/` — claude_pool · claude_process_manager · claude_runner · document_reader · normalizer_surface · redis_session_store

**Files (move):**
- `libs/services/claude_pool.py` → `libs/llm/engine/claude_pool.py`
- `libs/services/claude_process_manager.py` → `libs/llm/engine/claude_process_manager.py`
- `libs/services/claude_runner.py` → `libs/llm/engine/claude_runner.py`
- `libs/services/document_reader.py` → `libs/llm/engine/document_reader.py`
- `libs/services/normalizer_surface.py` → `libs/llm/engine/normalizer_surface.py`
- `libs/services/redis_session_store.py` → `libs/llm/engine/redis_session_store.py`

**Files (create):** `libs/llm/__init__.py` · `libs/llm/engine/__init__.py` ·
`tests/libs/llm/__init__.py` · `tests/libs/llm/engine/__init__.py` (all empty)

**Files (move — tests, per Clarify-log #5):**
- `tests/libs/services/test_claude_pool.py` → `tests/libs/llm/engine/test_claude_pool.py`
- `tests/libs/services/test_claude_pools_di.py` → `tests/libs/llm/engine/test_claude_pools_di.py`
- `tests/libs/services/test_claude_process_manager.py` → `tests/libs/llm/engine/test_claude_process_manager.py`
- `tests/libs/services/test_claude_runner.py` → `tests/libs/llm/engine/test_claude_runner.py`
- `tests/libs/services/test_document_reader.py` → `tests/libs/llm/engine/test_document_reader.py`
- `tests/libs/services/test_normalizer_surface.py` → `tests/libs/llm/engine/test_normalizer_surface.py`
- `tests/libs/services/test_redis_session_store.py` → `tests/libs/llm/engine/test_redis_session_store.py`
- `tests/libs/services/test_process_manager_mcp.py` → `tests/libs/llm/engine/test_process_manager_mcp.py`
- `tests/libs/services/test_run_once_tool_context.py` → `tests/libs/llm/engine/test_run_once_tool_context.py`

**Interfaces / known importers to rewrite:** `libs/providers/claude_pools.py` (imports `claude_pool`),
`libs/providers/infra.py` (verify), `tests/mock_server/e2e_harness.py:40`
(`from libs.services.claude_process_manager import ClaudeProcessManager` → `libs.llm.engine...`),
`tests/mock_server/client.py:122` (`from libs.services.claude_runner import drain_pending_streams` →
`libs.llm.engine...`). Package-form `from libs.services import claude_runner|normalizer_surface`
(5 test sites) handled by recipe step 2b.

**DIVERGENCE (found at Execute, 2026-06-29) — a 2nd source-path drift-lock the recipe's dotted
grep does NOT catch.** `test_send_emits_only_status_and_terminal_kinds` (in the moved
`test_claude_process_manager.py`, line ~520) reads the source via a **filesystem SLASH path string**:
`Path("libs/services/claude_process_manager.py").read_text()`. The recipe's sed + `grep==0` match the
DOTTED form (`libs\.services\.…`); a slash path (`libs/services/…`) is invisible to them, so this
drift-lock breaks with `FileNotFoundError` after the `git mv`. **HAND-EDIT required** (Step 3a below):
`Path("libs/services/claude_process_manager.py")` → `Path("libs/llm/engine/claude_process_manager.py")`.
A repo-wide audit of slash-path string refs to moved modules confirmed this is the ONLY *executable*
slash-path site; the rest are comments/docstrings (out of scope per Global Constraint — not touched).
A slash-path grep is added to Task 7 acceptance so this class can never silently regress again.

- [ ] **Step 1: Create packages + move sources + tests**

```bash
cd /root/clinic-bot
mkdir -p libs/llm/engine tests/libs/llm/engine
touch libs/llm/__init__.py libs/llm/engine/__init__.py tests/libs/llm/__init__.py tests/libs/llm/engine/__init__.py
for m in claude_pool claude_process_manager claude_runner document_reader normalizer_surface redis_session_store; do git mv libs/services/$m.py libs/llm/engine/$m.py; done
for t in claude_pool claude_pools_di claude_process_manager claude_runner document_reader normalizer_surface redis_session_store process_manager_mcp run_once_tool_context; do git mv tests/libs/services/test_$t.py tests/libs/llm/engine/test_$t.py; done
```

- [ ] **Step 2: Run suite to confirm the red**

Run: `pytest tests/libs/llm tests/mock_server -q 2>&1 | tail -15` → Expected: FAIL on `libs.services.claude_*`.

- [ ] **Step 3: Rewrite import sites (dotted + package form)**

```bash
cd /root/clinic-bot
for tok in claude_pool claude_process_manager claude_runner document_reader normalizer_surface redis_session_store; do
  grep -rlZ --include='*.py' "libs\.services\.$tok\b" . | grep -vz __pycache__ \
    | xargs -0 -r sed -i -E "s/\blibs\.services\.$tok\b/libs.llm.engine.$tok/g"
  grep -rlZ --include='*.py' "from libs\.services import $tok\b" . | grep -vz __pycache__ \
    | xargs -0 -r sed -i -E "s/from libs\.services import $tok\b/from libs.llm.engine import $tok/g"
done
```

- [ ] **Step 3a: Hand-edit the slash-path drift-lock (DIVERGENCE — see above)**

In `tests/libs/llm/engine/test_claude_process_manager.py` (~line 520):
```python
# BEFORE: src = Path("libs/services/claude_process_manager.py").read_text()
# AFTER:
    src = Path("libs/llm/engine/claude_process_manager.py").read_text()
```

- [ ] **Step 4: Confirm zero old refs (must print nothing)**

```bash
grep -rn --include='*.py' 'libs\.services\.claude_pool\b\|libs\.services\.claude_process_manager\b\|libs\.services\.claude_runner\b\|libs\.services\.document_reader\b\|libs\.services\.normalizer_surface\b\|libs\.services\.redis_session_store\b\|from libs\.services import \(claude_runner\|normalizer_surface\|claude_pool\|claude_process_manager\|document_reader\|redis_session_store\)' . | grep -v __pycache__
# slash-path (executable string literal) check for the moved engine source:
grep -rn --include='*.py' 'Path("libs/services/' . | grep -v __pycache__
```
Expected: empty.

- [ ] **Step 5: Run suite + wiring → green**

Run: `pytest tests/ -q` → PASS. Run: `python -Ic "import main"` → exit 0.

- [ ] **Step 6: Commit**

```bash
git add -A
git commit -m "refactor(libs): move claude engine services → libs/llm/engine/ (no behaviour change)"
```

**Definition of Done:** 6 engine modules under `libs/llm/engine/`; 9 tests under
`tests/libs/llm/engine/`; mock-server drain imports re-pointed; grep (Step 4) empty; full suite green.

**Risk / rollback:** medium (mock-server drain lists — if E2E renders error with
`ServerDisconnectedError`, a drain import was missed; re-check `client.py`/`e2e_harness.py`).
`git reset --hard HEAD` if red.

---

### Task 5: `llm/mcp/` — registry · server · tools/ (keep public-API re-exports)

**Files (move):**
- `libs/mcp/registry.py` → `libs/llm/mcp/registry.py`
- `libs/mcp/server.py` → `libs/llm/mcp/server.py`
- `libs/mcp/tools/` (incl. `__init__.py`, `read_file.py`) → `libs/llm/mcp/tools/`
- `libs/mcp/__init__.py` → `libs/llm/mcp/__init__.py` (KEEP its re-exports; rewrite its internal
  imports `libs.mcp.registry`/`libs.mcp.server` → `libs.llm.mcp.registry`/`libs.llm.mcp.server`).

**Files (move — tests):**
- `tests/libs/mcp/` (incl. `__init__.py`, `conftest.py`, `test_registry.py`, `test_server.py`,
  `test_read_file_tool.py`, `test_no_project_import.py`) → `tests/libs/llm/mcp/`

**Drift-lock to RE-POINT (not just import-rewrite) — `tests/libs/llm/mcp/test_no_project_import.py`:**
it computes the source dir as `pathlib.Path(__file__).resolve().parents[3] / "libs" / "mcp"`. After
the test moves one level deeper (`tests/libs/llm/mcp/…`) and the source moves to `libs/llm/mcp`, BOTH
must change:
- `parents[3]` → `parents[4]` (test is now `tests/libs/llm/mcp/<file>` → repo root is 4 parents up).
- `/ "libs" / "mcp"` → `/ "libs" / "llm" / "mcp"`.

**Interfaces:** `from libs.mcp import X` (7 package-form sites) keep working because
`libs/llm/mcp/__init__.py` retains the re-exports — only the prefix `libs.mcp` → `libs.llm.mcp`
changes. `from libs.mcp.<sub>` (20 sites) handled by recipe step 2a.

- [ ] **Step 1: Create package + move the whole mcp tree + tests**

```bash
cd /root/clinic-bot
mkdir -p libs/llm tests/libs/llm   # (already exist from Task 4 — harmless)
git mv libs/mcp libs/llm/mcp
git mv tests/libs/mcp tests/libs/llm/mcp
```

- [ ] **Step 2: Run suite to confirm the red**

Run: `pytest tests/libs/llm/mcp -q 2>&1 | tail -15` → Expected: FAIL on `libs.mcp...`.

- [ ] **Step 3: Rewrite import sites (covers the package `__init__` internal imports too)**

```bash
cd /root/clinic-bot
grep -rlZ --include='*.py' 'libs\.mcp\b' . | grep -vz __pycache__ \
  | xargs -0 -r sed -i -E 's/\blibs\.mcp\b/libs.llm.mcp/g'
```
(`\blibs\.mcp\b` matches `libs.mcp`, `libs.mcp.registry`, `from libs.mcp import`, and the `__init__`'s
own `from libs.mcp.registry import …` — all become `libs.llm.mcp…`.)

- [ ] **Step 4: Re-point the boundary drift-lock**

In `tests/libs/llm/mcp/test_no_project_import.py`:
```python
# BEFORE:  mcp_dir = pathlib.Path(__file__).resolve().parents[3] / "libs" / "mcp"
# AFTER:
    mcp_dir = pathlib.Path(__file__).resolve().parents[4] / "libs" / "llm" / "mcp"
```

- [ ] **Step 5: Confirm zero old refs (must print nothing)**

```bash
grep -rn --include='*.py' 'libs\.mcp\b' . | grep -v __pycache__
ls libs/mcp 2>/dev/null && echo "ERROR: libs/mcp still exists" || echo "ok: libs/mcp gone"
```
Expected: empty grep + "ok: libs/mcp gone".

- [ ] **Step 6: Run suite + wiring → green (boundary lock must pass against the NEW path)**

Run: `pytest tests/libs/llm/mcp/test_no_project_import.py -v` → PASS.
Run: `pytest tests/ -q` → PASS. Run: `python -Ic "import main"` → exit 0.

- [ ] **Step 7: Commit**

```bash
git add -A
git commit -m "refactor(libs): move mcp → libs/llm/mcp/ + re-point boundary drift-lock (no behaviour change)"
```

**Definition of Done:** `libs/llm/mcp/{__init__,registry,server,tools/}` exists with re-exports intact;
`tests/libs/llm/mcp/` holds all mcp tests incl. the re-pointed boundary lock (green); grep empty;
`libs/mcp/` gone; full suite green.

**Risk / rollback:** the boundary lock is the one file needing a hand-edit (parents index + path) —
double-check it PASSES at the new location (Step 6), not merely that it runs. `git reset --hard HEAD`
if red.

---

### Task 6: `reporting/` — builder (was services/report_builder) · workbook (was excel/) · report_window

**Files (move):**
- `libs/common/report_window.py` → `libs/reporting/report_window.py`
- `libs/excel/workbook.py` → `libs/reporting/workbook.py`
- `libs/services/report_builder.py` → `libs/reporting/builder.py`  *(note rename `report_builder`→`builder`)*
- `libs/common/channel_icons.py` → `libs/templates/channel_icons.py`  *(**DIVERGENCE found at Execute,
  2026-06-29**: design §5 line 90 mandates `channel_icons.py → templates/`, but NO task listed the move.
  Folded into Task 6 because `common/` must be empty before Task 7 deletes it. It is a pure-constants
  leaf (`from __future__` only) → no cycle into `templates/`. Importers use the dotted form only
  `libs.common.channel_icons` (no package-form, no slash-path). Its drift-lock
  `tests/libs/test_channel_icons_drift.py` does NOT import the module — it is a repo-wide custom-emoji
  scan whose `parents[2]` + `_MARKER_FILES` are independent of this move → stays in place, unedited;
  no unit test exists to mirror-move.)*

**Files (create):** `libs/reporting/__init__.py` (empty) · `tests/libs/reporting/__init__.py` (empty)

**Files (move — tests):**
- `tests/libs/common/test_report_window.py` → `tests/libs/reporting/test_report_window.py`
- `tests/libs/excel/test_workbook.py` → `tests/libs/reporting/test_workbook.py`
- *(no `test_report_builder.py` exists — Clarify-log #2 — nothing to move.)*

**Interfaces:** `reporting/report_window.py` imports `from libs.core import timezone` (already rewritten
in Task 1). `reporting/builder.py` imports `libs.models.report_file` — UNCHANGED. `excel/__init__.py`
re-exported `ReportWorkbook, SheetSpec`; we drop that (no shim) and rewrite the 2 package-form sites to
`from libs.reporting.workbook import …`. The module path token changes:
`libs.common.report_window` → `libs.reporting.report_window`; `libs.excel.workbook` →
`libs.reporting.workbook`; `libs.services.report_builder` → `libs.reporting.builder`.

- [ ] **Step 1: Create package + move sources + tests**

```bash
cd /root/clinic-bot
mkdir -p libs/reporting tests/libs/reporting
touch libs/reporting/__init__.py tests/libs/reporting/__init__.py
git mv libs/common/report_window.py libs/reporting/report_window.py
git mv libs/excel/workbook.py libs/reporting/workbook.py
git mv libs/services/report_builder.py libs/reporting/builder.py
git mv libs/common/channel_icons.py libs/templates/channel_icons.py   # divergence: design §5 move missed by all tasks
git mv tests/libs/common/test_report_window.py tests/libs/reporting/test_report_window.py
git mv tests/libs/excel/test_workbook.py tests/libs/reporting/test_workbook.py
```

- [ ] **Step 2: Run suite to confirm the red**

Run: `pytest tests/ -q 2>&1 | tail -15` → Expected: FAIL on `libs.common.report_window` / `libs.excel.workbook` / `libs.services.report_builder`.

- [ ] **Step 3: Rewrite import sites (dotted + package + the `builder` rename)**

```bash
cd /root/clinic-bot
grep -rlZ --include='*.py' 'libs\.common\.report_window\b' . | grep -vz __pycache__ \
  | xargs -0 -r sed -i -E 's/\blibs\.common\.report_window\b/libs.reporting.report_window/g'
# excel.workbook dotted + package form:
grep -rlZ --include='*.py' 'libs\.excel\.workbook\b' . | grep -vz __pycache__ \
  | xargs -0 -r sed -i -E 's/\blibs\.excel\.workbook\b/libs.reporting.workbook/g'
grep -rlZ --include='*.py' 'from libs\.excel import' . | grep -vz __pycache__ \
  | xargs -0 -r sed -i -E 's/from libs\.excel import/from libs.reporting.workbook import/g'
# report_builder → builder (module RENAME):
grep -rlZ --include='*.py' 'libs\.services\.report_builder\b' . | grep -vz __pycache__ \
  | xargs -0 -r sed -i -E 's/\blibs\.services\.report_builder\b/libs.reporting.builder/g'
grep -rlZ --include='*.py' 'from libs\.services import report_builder\b' . | grep -vz __pycache__ \
  | xargs -0 -r sed -i -E 's/from libs\.services import report_builder\b/from libs.reporting import builder/g'
# channel_icons → templates (divergence move; dotted form only):
grep -rlZ --include='*.py' 'libs\.common\.channel_icons\b' . | grep -vz __pycache__ \
  | xargs -0 -r sed -i -E 's/\blibs\.common\.channel_icons\b/libs.templates.channel_icons/g'
```

- [ ] **Step 4: Confirm zero old refs (must print nothing)**

```bash
grep -rn --include='*.py' 'libs\.common\.report_window\b\|libs\.excel\b\|libs\.services\.report_builder\b\|from libs\.services import report_builder\b\|libs\.common\.channel_icons\b' . | grep -v __pycache__
```
Expected: empty.

- [ ] **Step 5: Run suite + wiring → green**

Run: `pytest tests/ -q` → PASS. Run: `python -Ic "import main"` → exit 0.

- [ ] **Step 6: Commit**

```bash
git add -A
git commit -m "refactor(libs): consolidate report_builder + excel/workbook + report_window → libs/reporting/ (no behaviour change)"
```

**Definition of Done:** `libs/reporting/{builder,workbook,report_window}.py` exist; their tests under
`tests/libs/reporting/`; grep (Step 4) empty; full suite green. `libs/common/`, `libs/services/`,
`libs/excel/` now contain only their `__init__.py` (+ `__pycache__`).

**Risk / rollback:** the `report_builder`→`builder` rename is the one place a name (not just a path)
changes — verify both the dotted and package-import forms were rewritten (Step 4). `git reset --hard HEAD` if red.

---

### Task 7: Cleanup, rule-file edits, final acceptance + grep==0

**Files (delete — now-empty packages):** `libs/common/` · `libs/services/` · `libs/excel/` ·
`tests/libs/common/` · `tests/libs/services/` · `tests/libs/excel/` (each holds only `__init__.py`
+ `__pycache__` at this point — verify before deleting).

**Files (edit — the 4 owner-authorized rule files, design §8):**
- `.claude/rules/timezone.md` — every `libs/common/timezone.py` → `libs/core/timezone.py`;
  `libs.common.timezone.datetime` / `libs.common.timezone.business_today` (test-patch targets, line ~29)
  → `libs.core.timezone.datetime` / `libs.core.timezone.business_today`; the "ONE clock module" path
  on lines 2, 7, 9, 15, 18, 25, 29.
- `.claude/rules/templates.md` — line 6 `_t/_plural in `libs/i18n.py`` → `libs/core/i18n.py`;
  line 25 `All bilingual via libs.i18n._t` → `libs.core.i18n._t`.
- `.claude/rules/testing.md` — line 20 `the shared clock in libs/common/` → `libs/core/`;
  `all from libs/common/timezone.py` → `libs/core/timezone.py`.
- `.claude/rules/database.md` — line 14 `_city_display() / _blood_type_display() in libs/i18n.py`
  → `libs/core/i18n.py`.

**NOT edited (Clarify-log #3):** `CLAUDE.md:30` (`libs.i18n._t`) — recorded as a hand-off PROPOSAL to
the owner, not applied (CLAUDE.md is owner-governed; not in this phase's authorization).

- [ ] **Step 1: Verify the three packages are truly empty, then delete**

```bash
cd /root/clinic-bot
for d in libs/common libs/services libs/excel; do echo "== $d =="; ls -A "$d" | grep -v __pycache__; done
# Expect each to show ONLY __init__.py. Then:
git rm -r libs/common libs/services libs/excel
git rm -r tests/libs/common tests/libs/services tests/libs/excel
```
(If any non-`__init__.py` file remains, STOP — a module was missed; move it to its correct home first.)

- [ ] **Step 2: Edit the 4 rule files**

Apply the path substitutions listed above. Verify after:
```bash
grep -rn 'libs/common\|libs\.common\|libs/i18n\|libs\.i18n\|libs/services\|libs/excel\|libs/mcp\b' .claude/rules/
```
Expected: empty (all rule citations now point to new homes).

- [ ] **Step 3: FINAL acceptance — grep==0 for every old path (must all print nothing)**

```bash
cd /root/clinic-bot
echo "--- source/test old-path refs (expect empty) ---"
grep -rn --include='*.py' 'libs\.common\b\|libs\.services\b\|libs\.excel\b' . | grep -v __pycache__
grep -rn --include='*.py' 'libs\.i18n\b\|libs\.config\b\|libs\.errors\b\|libs\.logging_config\b\|libs\.lab_registry\b\|libs\.bot_info\b\|libs\.mcp\b' . | grep -v __pycache__
echo "--- executable slash-path string literals to moved homes (expect empty) ---"
grep -rn --include='*.py' 'Path("libs/services/\|Path("libs/common/\|Path("libs/excel/\|Path("libs/mcp/' . | grep -v __pycache__
echo "--- dirs gone (expect 'No such file') ---"
ls libs/common libs/services libs/excel 2>&1
```
Expected: empty greps + "No such file or directory" for the three dirs.

- [ ] **Step 4: Full quality gate**

```bash
pytest tests/ -q              # Expected: PASS (same count as phase start; 0 new failures/errors)
mypy .                        # See DIVERGENCE note below — expect ZERO NEW errors vs baseline, not absolute-clean
ruff check .                  # Expected: clean (All checks passed)
python -Ic "import main"      # Expected: exit 0, no output
```
(Run via the project's `/lint` for the mypy+ruff+PyCharm combination if preferred; ruff must be clean.)

**DIVERGENCE (found at Execute, 2026-06-29) — whole-repo `mypy .` is NOT absolute-clean at baseline.**
The plan's "mypy clean" acceptance assumed a green baseline; it is not. `mypy .` reports **45 pre-existing
errors in 4 test files** (`tests/lab/services/test_lab_intake_service.py`,
`tests/lab/services/test_slotting.py`, `tests/libs/.../test_claude_pools_di.py`, `tests/libs/test_config.py`)
— all `no-untyped-def` / `await object` (AsyncMock) typing debt, NONE on import lines. Verified IDENTICAL
(same 45, same 4 files) at the pre-phase commit `c96391da` via a throwaway worktree → **this refactor
introduces ZERO new mypy errors** (a pure import-path move is type-neutral). The project's `/lint` checks
CHANGED files only, so this whole-repo debt is normally invisible. Acceptance is therefore "0 NEW mypy
errors vs baseline" (met), not absolute-clean. Fixing the 45 is OUT of scope (pre-existing, unrelated
test-typing debt) → recorded as a hand-off observation for the owner.

- [ ] **Step 5: Commit**

```bash
git add -A
git commit -m "refactor(libs): delete emptied common/services/excel + update rule-file path citations (no behaviour change)"
```

**Definition of Done:** `libs/common`, `libs/services`, `libs/excel` (+ their test mirrors) deleted;
the 4 rule files cite only new paths; every acceptance grep is empty; `pytest tests/` + `mypy` + `ruff`
+ `import main` all green; the `libs/` tree matches design §4 (with `topics/` added).

**Risk / rollback:** deleting packages is the only irreversible-ish step — Step 1's empty-check guards
it; if the suite was green through Task 6, the dirs are provably empty of modules. `git reset --hard HEAD`
reverts the commit; `git mv` history makes any single module recoverable.

---

## Spec-coverage map (design → task)

| Design ref | Requirement | Task(s) |
|---|---|---|
| §4 / §5 | `core/` (11 modules incl. i18n=229 sites) | Task 1 |
| §4 / §5 | `telegram/` absorbs bot_info + 4 common helpers | Task 2 |
| §5 OMISSION (owner) | `topic_service` → `topics/` | Task 3 |
| §4 / §5 | `llm/engine/` (6 claude services) | Task 4 |
| §4 / §5 | `llm/mcp/` (registry/server/tools + boundary lock) | Task 5 |
| §4 / §5 | `reporting/` (builder + workbook + report_window) | Task 6 |
| §5 | delete empty `common/ services/ excel/` | Task 7 |
| §6 | mechanical no-shim import rewrite, repo-wide | Norms recipe + every task Step 3 |
| §7 | tests mirror the move; drift-locks re-pointed | every task (test moves) + Task 5 (boundary lock) + Task 1 (country_source_drift) + Task 4 (mock drain) |
| §8 | edit the 4 rule files | Task 7 Step 2 |
| §9 | core-first ordering (cycle avoidance) | Task graph order; verified `core→models` one-way |
| §10 | green suite · mypy · ruff · import main · grep==0 | Task 7 Steps 3–4 (+ green gate every task) |

No orphan requirement; no orphan task.

---

## Suggested skill/rule improvements (for the owner — NOT applied)

1. **`CLAUDE.md:30`** cites `libs.i18n._t(ru, uz)`; after this phase the correct path is
   `libs.core.i18n._t`. Propose updating it (owner-governed file; deferred to owner approval).
2. **Design §7 inaccuracy** (informational): it claims a `report_builder` test moves to
   `tests/libs/reporting/`, but no such test exists. Harmless; noted so future readers don't hunt.

---

## Self-review (dev-plan §6 — done in main context, fresh eyes)

- **CONSISTENCY:** every design §5 row → a task (coverage map); `topics/` (owner) added; terminology
  (`core/llm/engine/llm/mcp/reporting/topics`) matches design + owner decision. ✓
- **COMPLETENESS:** no open Clarify item; every moved module has a move step + import rewrite + test
  move + grep verify; both dotted AND package-import forms covered (grep-enumerated the package forms
  so none are missed); drift-locks (boundary parents-index+path, mock drain, country_source_drift)
  each have an explicit step. ✓
- **GRANULARITY:** 7 batch-tasks, each independently testable (green suite) and reviewer-rejectable
  (one batch can be rejected without the others); no placeholders, no "etc." — every command is literal. ✓
- **DEPENDENCY:** topological — `core/` first (verified `core→models` one-way, `core→middleware`
  type-only, intra-core edges rewritten); Tasks 2–6 depend only on `core/`; Task 7 (delete + rules)
  last. No two-deploy migration (no DB change). ✓
- **TESTABILITY:** each task states the exact run command + expected output (red then green) + the
  grep==0 confirmation. ✓
- **FRESH-EXECUTOR:** a zero-context engineer can run each batch's literal `git mv`/`sed`/`grep`/`pytest`
  blocks without a judgement call; the canonical recipe is defined once and parameterized per batch. ✓
- **SAFETY:** the only irreversible step (Task 7 delete) is guarded by an explicit empty-check; every
  task's rollback is `git reset --hard HEAD` (un-pushed); `git mv` preserves recoverable history. ✓

**Finding fixed on re-review (string-literal targets + logging tag):** the first pass under-specified
the ≈40 string-literal `patch(...)`/`monkeypatch.setattr(...)`/logger-name targets that embed the old
dotted paths. Verified the text-based recipe rewrites them correctly (required — a stale patch string
`ModuleNotFoundError`s) and that `logging_config._module_for` keys on the `"claude"` substring, so the
`module` log tag is unchanged (proof the move is logging-behaviour-neutral). Added an explicit
"String-literal targets" + "Logging tag preserved" block to Norms. No other findings; re-check clean.
