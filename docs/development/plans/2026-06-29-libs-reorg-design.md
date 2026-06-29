# libs/ reorganization — design (pragmatic layout "A")

**Status:** Design (brainstorming) — awaiting owner review before Plan.
**Date:** 2026-06-29
**Scope:** internal reorganization of `libs/` ONLY. Pure refactor-move — **zero behaviour change**.
**Out of scope (separate later phases):** `apps/` move, repo-root `ai/` brain-bundle consolidation, `docs/` + `scripts/` reorg. This doc touches `libs/` source, its mirrored tests, and the path citations in the 4 rule files below — nothing else.

This is the first slice of the broader repo-architecture restructure. The umbrella restructure (apps/ · ai/ · scripts/ · docs/) will be sliced into its own phases; THIS phase is `libs/` only, by the owner's instruction.

---

## 1. Goal & principles

**Goal:** kill the `common/` junk-drawer and the 6 homeless modules at `libs/` root; group the Claude engine and the report generator into named folders; so the folder name alone tells where a thing lives as the project grows.

**Principles (validated against Clean/Hexagonal + Nx + cosmicpython conventions, filtered to "only folders backed by real existing content"):**
- Group `libs/` by **technical concern** (apps are grouped by domain; the shared layer is grouped by type).
- **No speculative/empty folders.** Every folder below holds real modules that exist today.
- **No `adapters/` wrapper** — only one external adapter exists today (`telegram/`); a wrapper around a single child is itself a speculative bucket. Introduce `adapters/` only when a 2nd external wrapper appears.
- **Pragmatic naming ("A"):** keep the already-clear familiar names (`models/`, `templates/`, `providers/`, `scheduler/`, `repositories/`, `middleware/`, `flows/`, `api/`) flat. Adopt the high-value new groupings only where they add clarity: `core/`, `llm/`, `reporting/`.
- **Dependency direction one-way:** `core/` imports nothing else in `libs/`; `telegram/ · llm/ · reporting/` may depend on `core/`, never the reverse. Splitting `common/` must not create import cycles → land `core/` first.
- **No compatibility shims / re-exports** (YAGNI). Every import site is rewritten; `mypy` + the full suite catch misses.

---

## 2. Locked decisions

- Layout **"A" (pragmatic)** — confirmed by owner.
- Engine folder named **`llm/`** (not `ai/`, not `claude/`) — confirmed. Reason: repo-root `ai/` (later phase) holds the brain BUNDLES (prompts/skills); `libs/llm/` holds the ENGINE CODE (Python). Distinct names avoid the "two ai/" confusion.
- **`reporting/` stays in `libs/`** — report generation has 2 consumers (potential 📊 / `report_potential` + QA assistant), so the monorepo rule "used by 2+ → libs/" keeps it shared. Folds the orphan single-file `excel/` package in.
- `common/`, `services/`, `excel/` packages **disappear**.
- **`i18n.py` → `core/i18n.py`** — confirmed by owner. Accepts the largest single churn (**229 files** import `libs.i18n`); mechanical rename, suite-verified. All primitives live in `core/`.

## 3. Decisions to confirm at review

- **`channel_icons.py` → `templates/`** (it's a rendering-icon constant) — low-stakes; could be `core/`.
- **`ad_sources.py` → `core/`** (tiny domain-constant + helper) — low-stakes; could be `models/`.

---

## 4. Target `libs/` tree (A)

```
libs/
  core/          config · errors · i18n · logging_config · constants · timezone ·
                 phone · date_format · discovery · lab_registry · ad_sources
  telegram/      calendar · colored_button · delete_messages · edit_message · filters ·
                 llm_message · manager_lookup · markdown_html ·
                 bot_info · autodelete · message_tracker · schedule_delete · telegram_error_handler
  llm/           engine/  (claude_pool · claude_process_manager · claude_runner ·
                           document_reader · normalizer_surface · redis_session_store)
                 mcp/     (registry · server · tools/)
  reporting/     builder (was services/report_builder) · workbook (was excel/) · report_window
  models/        contact · contact_phone · enums · manager · qa_surface · report_file
  templates/     (12 files incl. claude_banners) · channel_icons
  providers/     ad_intake · claude_pools · infra            # flat (A)
  scheduler/     scheduler                                    # flat (A)
  middleware/    dialog/ · dispatcher/ · feature/             # unchanged
  flows/         date_picker · preconfirm · text_input_llm · text_step
  api/           routes/
  repositories/  protocols                                    # flat (A)
  ad_intake/     channel · models · pool_flags · protocols · repo · round_robin · service
  dev/           redis_hooks
```

> `libs/llm/` = engine CODE (Python). The repo-root `ai/` (brain prompt bundles) is a DIFFERENT, later phase — not in scope here.

---

## 5. Full move table (every changed module)

| From | To |
|---|---|
| `libs/bot_info.py` | `libs/telegram/bot_info.py` |
| `libs/config.py` | `libs/core/config.py` |
| `libs/errors.py` | `libs/core/errors.py` |
| `libs/i18n.py` | `libs/core/i18n.py` |
| `libs/logging_config.py` | `libs/core/logging_config.py` |
| `libs/lab_registry.py` | `libs/core/lab_registry.py` |
| `libs/common/constants.py` | `libs/core/constants.py` |
| `libs/common/timezone.py` | `libs/core/timezone.py` *(GOTCHA: hardcoded in `timezone.md`)* |
| `libs/common/phone.py` | `libs/core/phone.py` |
| `libs/common/date_format.py` | `libs/core/date_format.py` |
| `libs/common/discovery.py` | `libs/core/discovery.py` |
| `libs/common/ad_sources.py` | `libs/core/ad_sources.py` *(low-stakes §3)* |
| `libs/common/autodelete.py` | `libs/telegram/autodelete.py` |
| `libs/common/message_tracker.py` | `libs/telegram/message_tracker.py` |
| `libs/common/schedule_delete.py` | `libs/telegram/schedule_delete.py` |
| `libs/common/telegram_error_handler.py` | `libs/telegram/telegram_error_handler.py` |
| `libs/common/channel_icons.py` | `libs/templates/channel_icons.py` *(low-stakes §3)* |
| `libs/common/report_window.py` | `libs/reporting/report_window.py` |
| `libs/excel/workbook.py` | `libs/reporting/workbook.py` |
| `libs/services/report_builder.py` | `libs/reporting/builder.py` |
| `libs/services/claude_pool.py` | `libs/llm/engine/claude_pool.py` |
| `libs/services/claude_process_manager.py` | `libs/llm/engine/claude_process_manager.py` |
| `libs/services/claude_runner.py` | `libs/llm/engine/claude_runner.py` |
| `libs/services/document_reader.py` | `libs/llm/engine/document_reader.py` |
| `libs/services/normalizer_surface.py` | `libs/llm/engine/normalizer_surface.py` |
| `libs/services/redis_session_store.py` | `libs/llm/engine/redis_session_store.py` |
| `libs/mcp/registry.py · server.py · tools/` | `libs/llm/mcp/…` |
| **unchanged** | `models/ · templates/* · providers/ · scheduler/ · middleware/ · flows/ · api/ · repositories/ · ad_intake/ · dev/ · telegram/ (8 existing helpers)` |
| **deleted (empty)** | `libs/common/ · libs/services/ · libs/excel/` |

---

## 6. Import-rewrite strategy + measured churn

Mechanical rewrite of every import site to the new paths; **no shims**.

Measured (grep, 2026-06-29):
| Old path | Import-site files |
|---|---|
| `libs.i18n` | **229** *(dominates churn — owner-confirmed move)* |
| `libs.{config,errors,logging_config,lab_registry,bot_info}` | 138 |
| `libs.common.*` | 107 |
| `libs.services.*` | 60 |
| `libs.mcp.*` | 21 |
| `libs.excel.*` | 4 |

Method: grep each old module path → rewrite to new → `mypy` + `ruff` + full suite + `python -Ic "import main"` confirm zero misses. Land `core/` first (others depend on it). Watch for cycles surfaced by splitting `common/` (a telegram-helper importing a core primitive is fine; the reverse is not).

---

## 7. Tests mirror the move

Tests mirror source (`testing.md` #17), so test dirs move with their modules:
- `tests/libs/common/*` → split into `tests/libs/core/*` + `tests/libs/telegram/*` + `tests/libs/reporting/*`
- `tests/libs/services/*` → `tests/libs/llm/engine/*` (+ report_builder test → `tests/libs/reporting/`)
- `tests/libs/mcp/*` → `tests/libs/llm/mcp/*`
- `tests/libs/excel/*` → `tests/libs/reporting/*`
- ~85 test files reference the old paths (imports) and get rewritten alongside.

Genuine drift-locks to re-point (not just import rewrites): `tests/libs/mcp/test_no_project_import.py` (boundary grep), `tests/libs/common/test_country_source_drift.py`, `tests/mock_server/client.py` + `e2e_harness.py` (drain-render path lists), `tests/libs/middleware/test_content_filter_drift.py`, `tests/libs/logging/test_behaviour_capture.py`.

---

## 8. Rule-file edits (owner-authorized for this phase)

Exactly **4** rule files cite the old paths (grep-confirmed):
- **`timezone.md`** — `libs/common/timezone.py` → `libs/core/timezone.py` (it declares the "ONE clock module" path — must update).
- **`templates.md`** — any `libs/templates/<file>` cites stay valid; update only if a moved module (e.g. channel_icons) is referenced.
- **`testing.md`** — update cited example paths (`libs/common/*`, `libs/services/*`) to new homes.
- **`database.md`** — update any cited `libs/*` path that moved.

Exact line edits enumerated at Plan (grep `.claude/` + `CLAUDE.md` for each old path). `CLAUDE.md` DI/LLM-provider references to `libs/services/claude_*` / `libs/mcp` → `libs/llm/…` if present.

---

## 9. Risks / gotchas

- **Volume.** Hundreds of mechanical import edits; do atomically per old-path, verify with mypy+suite after each batch. The `i18n` move alone is 229 files (§3).
- **`timezone.md` hardcode** — must be edited in the same phase or the rule contradicts the code.
- **Import cycles** — dissolving `common/` can expose a hidden cycle; `core/` must not import `telegram/`/`llm/`/`reporting/`. Land `core/` first.
- **Frozen-rule contradiction** — this phase edits `.claude/rules/*` (owner-authorized). Without that authorization the move is blocked; it is recorded here.

---

## 10. Acceptance

- `pytest tests/call_bot tests/libs tests/potential` green; full `pytest tests/` green.
- `mypy` clean · `ruff` clean.
- `python -Ic "import main"` succeeds (app wiring intact).
- All drift-locks pass (boundary, content-filter, behaviour-capture, mock-parity).
- No `libs/common`, `libs/services`, `libs/excel` references remain (grep == 0).

---

## 11. Out of scope (explicit)

Behaviour changes of any kind · `apps/` move · repo-root `ai/` brain bundles + `ai/skills/` · `docs/` reorg · `scripts/` reorg · renaming `models/`→`domain/` or `templates/`→`presentation/` (rejected in favour of pragmatic A).
