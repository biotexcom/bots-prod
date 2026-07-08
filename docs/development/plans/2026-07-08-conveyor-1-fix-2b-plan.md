# conveyor-1-fix-2b — plan (engine & anti-fraud, round 2)

> **For the executor:** run via `dev-execute`, task-by-task TDD, one commit per task.
> Steps use checkbox (`- [ ]`) syntax for tracking. Subagents are FORBIDDEN.

**Goal:** ship the engine half of fix-2: (1) Sonnet 5 on the Claude reasoning surfaces,
(2) per-read vision routing (passport→Claude, bulk/video→Gemini) with dynamic-order
escalation, (3) the cross-contact duplicate-file anti-fraud guard, (4) the
`lab_partners` topic-columns DROP migration.

**Architecture:** all four items ride EXISTING machinery — the `SurfaceConfig` model
registry, the `VisionReader` port pair behind `DocumentReaderService`, the pure
`apply_slotting` code authority + `FileTrail`/`lab_events` atomic write, and the
namespaced SQL migration runner. One new pure module (`libs/vision/route.py`), one new
tiny model (`apps/lab/models/duplicate.py`), one new repo method, two new SQL files.

**Tech stack:** Python 3.13, asyncpg (no ORM), Pydantic frozen models, Dishka DI,
structlog, pytest-asyncio (`-n auto`, per-worker PG on :5433), Claude Code CLI
subprocess engine (`ClaudeModel = Literal["sonnet", "opus"]`).

**Design (read FIRST):** `docs/development/plans/2026-07-08-conveyor-1-fix-2b-design.md`.
Rules to read: `.claude/rules/database.md` §15–20 · `.claude/rules/logging.md` ·
`.claude/rules/error-handling.md` §4 · `.claude/rules/testing.md` §1/§11/§27.

## Global constraints

- The working tree carries the owner's uncommitted TEMP edit
  (`libs/llm/engine/normalizer_surface.py:131` `model=MODEL_SONNET`). Do NOT revert it.
  Task 1 rewrites its comment (same value) and commits it WITH the flipped tests in ONE
  commit — no intermediate red state.
- QA stays Opus (`apps/qa/providers/qa_provider.py` + `test_qa_provider_model.py`) —
  owner 2026-06-16. Any task that turns that test red is WRONG.
- `ClaudeProcessManager` class default and `test_claude_process_manager.py`
  explicit-arg passthrough test — NOT touched.
- Bilingual UI: every new user-facing string via `libs.core.i18n._t(ru, uz)`; the lab
  group renders hard-UZ.
- No cross-project imports. `LabRepository` may JOIN `call_bot.contacts` in SQL (design
  §4.3 — plain SQL is not an import).
- Migrations: new-file-only (database.md §18); `call_bot/022` and `lab/007` are the
  next free numbers (verified: call_bot has 001–017,019–021; lab has 001–006).
- Snippet lines ≤88 cols (ruff).
- Test command (testing.md §1): `pytest tests/apps/call_bot/ tests/libs/ tests/apps/potential/`
  does NOT include `tests/apps/lab/` — lab tasks run `pytest tests/apps/lab/` explicitly;
  the final gate runs full `pytest tests/`.
- Deploy is OUT of scope (conduit pre-big-bang hold). No push to `main`.

## Skill audit trail (§2 of dev-plan)

- READ `python-idioms` — guard clauses, EAFP, frozenset/comprehension idioms used in
  route fn + guard code.
- READ `error-handling-patterns` — no new catches in `record()` (asyncpg errors keep
  propagating to the MCP boundary, matrix row "bug/infra → middleware"); no log-and-raise.
- READ `structured-logging` — new events named snake_case, kwargs not f-strings,
  contextvars already bound by `intake_file` (`flow_run_id`, `lab_send_id`).
- READ `python-testing-strategies` — AAA, factory fixtures, AsyncMock at boundaries,
  real-PG repo tests, `loop_scope` discipline.
- READ `postgres-patterns` (+ `references/performance.md` expression-index section) —
  partial B-tree expression index; `$1` params; join form verified by live EXPLAIN.
- READ `python-layered-architecture` — `ForeignDuplicate` placed in `apps/lab/models/`
  so the repository never imports from services (downward-only imports).
- READ `python-design-patterns` — route = pure function + frozen dataclass (no class
  hierarchy); enum+dict dispatch kept for `_STATUS_LINES`.
- SKIM `test-quality` — property tests: route totality loop; slotting property suite
  extended by construction (existing `@given` tests keep passing untouched).
- SKIP `async-python-patterns` — no new tasks/concurrency/cancellation; the guard is one
  awaited repo call inside the already-locked `record()` flow.
- SKIP `telegram-features` / `mock-telegram-server` — no new handlers, keyboards, FSM, or
  Telegram API methods; `file_reply` only changes a rendered string.
- SKIP `redis-patterns` — no Redis change (kill-switch/escalator untouched).
- SKIP `fastapi-patterns` — no API routes touched.
- SKIP `python-performance` — no hot path: route is O(1) pure; guard adds one indexed
  lookup + one PK fetch per `record()` (operator-paced, not UI-paced).
- SKIP `docker-patterns`/`docker-networking-images` — no deployment change.
- SKIP `claude-api` — no Anthropic API/SDK use; the engine is the Claude Code CLI
  subprocess and the change only re-points the existing `ClaudeModel` Literal aliases.
- N/A `dry` catalog — `.claude/skills/dry/` does not exist yet (concept phase only,
  verified 2026-07-08); no card to update.

## External-API verification ledger (§3 of dev-plan)

| Dep / fact | What was proven | Source (this session) |
|---|---|---|
| PostgreSQL DDL: `ALTER TABLE … DROP COLUMN IF EXISTS x, DROP COLUMN IF EXISTS y` | executes | live probe on `bots_dev` in a rolled-back txn |
| PostgreSQL DDL: partial B-tree expression index `((payload->>'file_id')) WHERE event_type='analysis_slotted'` | executes; query must repeat the exact expression | live probe (rolled-back txn) + postgres-patterns `references/performance.md:61` |
| Guard lookup SQL (4-table join, `->>` join condition, `ORDER BY le.id DESC LIMIT 1`) | valid; planner accepts | live `EXPLAIN` on `bots_dev` |
| Claude CLI model alias `"sonnet"` = Sonnet 5 | shipped `ClaudeModel` Literal (`claude_process_manager.py:43-47`); the owner's TEMP edit has served the live producer dialog on it since 2026-07-07 | repo + owner live test (design §1) |
| Pydantic additive JSONB fields parse old rows via defaults | precedent fields `collected_reported`, `ref_version` (`apps/lab/models/snapshot.py:30-34,77`) + database.md §20 | repo |
| Test-PG template rebuild picks up new migrations | template is rebuilt once per pytest SESSION (`tests/conftest.py:128,143-146`) — a new SQL file applies on the next run, no stale-template trap | repo |
| google-genai / stamina / aiogram | NOT touched by this phase | diff scope |

No fact is deferred to Execute as unverifiable.

## Norms & safeguards

- **Logging (new events, all with the kwargs shown; INFO unless said otherwise):**
  `document_read_started` gains `file_id=`, `route=`, `rule=` (Task 3);
  `lab_duplicate_foreign_detected` (send_id, contact_id, duplicate_of_contact_id,
  file_id); `lab_duplicate_guard_skipped` WARNING (send_id, reason, file_id). No new
  error-topic page for the guard — it is a business signal (F4 precedent). Register the
  lab events in `docs/system/apps/lab/logging-events.md` (Task 8).
- **Errors:** the guard performs read-only DB calls inside `record()` — NO new
  try/except; asyncpg errors keep today's propagation path (MCP tool boundary), same as
  the existing `self._repo.get(send_id)` call (error-handling.md §4: local-PG repos get
  no stamina).
- **Typing:** `RouteRule` StrEnum; reuse `LlmProvider` StrEnum for readers;
  `VisionRoute` + `ForeignDuplicate` frozen `slots=True` dataclasses; `FileTrail`
  additive `int | None` / `str | None` fields; `file_reply` param
  `duplicate_of_name: str | None = None`. No bare `str` for any closed set.
- **Invariants that must not break:** `apply_slotting` ALWAYS appends exactly one
  `FileTrail` entry; the double-page invariant (≤1 error-topic line per read) now holds
  for BOTH reader orders; `llm_usage` stays Gemini-only accounted (the recorder lives
  inside `GeminiVisionReader` — position-independent, nothing to change); J2 idempotent
  re-record for the same girl unchanged.
- **Timezone:** no new clocks, no `timezone.md` row (no time handling changes).

## Clarify log (all closed — nothing open)

- **C1** Two extra "opus"-named test files found beyond the design's list
  (`test_treatment_opus_injection_driftlock.py`, `test_treatment_opus_wiring_e2e.py`):
  both are model-agnostic (grep a CLASS name / assert a mock) — they stay green.
  Resolution: update their docstrings + the `_OPUS_TYPE` variable name in Task 1;
  filenames KEPT (renaming would orphan the reference in
  `docs/system/apps/potential/normalizer/potential-normalizer-lifecycle.md` until Task 8
  and churn history for zero behavior).
- **C2** `file_reply` signature: additive third parameter
  `duplicate_of_name: str | None = None` — both prod call sites pass the trail field;
  the existing 2-arg test call stays valid.
- **C3** `ForeignDuplicate` lives in NEW `apps/lab/models/duplicate.py` — the repository
  returns it and `slotting.py` consumes it; models is the only home that keeps imports
  pointing downward (repo must not import from services).
- **C4** `document_read_started` MOVES to after the files-row resolution (that is where
  the route is known) and gains `file_id`/`route`/`rule`. The pre-resolution failure
  paths keep their own explicit events (`read_file_no_file_id`,
  `read_file_unknown_file_id`, escalator `KILLED`) — no capture loss. No existing test
  pins the started-event position (verified by reading `test_document_reader.py`).
- **C5** Both-readers-down axis rule generalized PROVIDER-keyed (position-independent):
  the Claude-SIDE cause (whichever position Claude held) wins the `claude:{cause}`
  throttle axis when it is in `_CLAUDE_CAUSES`; otherwise page on the Gemini-side cause.
  For today's Gemini-primary order this reduces to the exact current behavior (every
  cause the Claude adapter can produce — CLAUDE_STREAM/CREDIT/AUTH — is in
  `_CLAUDE_CAUSES`), so no existing pin moves.
- **C6** Design §4.3 says capture attribution uses "send already fetched in the flow" —
  in code `intake_file` has NOT fetched the send at capture time
  (`lab_intake_service.py:449-458`). Resolution: one `await self._repo.get(send_id)`
  (PK fetch) before the capture call, used only when a fresh files row is written.
- **C7** Guard status line wording (design left it to Execute; pin it now so nothing is
  invented later): ru «⛔ Файл другой девушки» / uz «⛔ Boshqa qizning fayli»; the reply
  appends `: {display_name}` via `file_reply`.
- **C8** Knowledge-sync list EXTENDED beyond design §6 (grep for model/routing/columns
  mentions): + `docs/system/libs/llm/engine/surfaces.md`,
  `docs/system/apps/potential/llm-normalization.md`,
  `docs/system/apps/potential/normalizer/potential-normalizer-lifecycle.md`,
  `docs/system/libs/llm/mcp/tools/read-file-service.md`,
  `docs/system/apps/lab/logging-events.md`. (`lab-partners.md` lives under
  `docs/system/apps/lab/`, not `libs/` — the hand-off's `libs/intake.md` path does not
  exist; the real intake spec is `docs/system/apps/lab/intake.md`.)
- **C9** Route totality: a unit test iterates `FileCategory × Surface × 3 mimes` and
  asserts a `VisionRoute` is always returned with `fallback != primary` — a new enum
  member can never fall through.
- **C10** `record()` runs the guard UNCONDITIONALLY (the MCP `record_analysis` schema
  cannot set `duplicate_of`); a poller re-run re-evaluates it with identical outcome
  (same-girl siblings are excluded by `contact_id <>`), so idempotency holds.
- **C11** `test_normalizer_brain.py` comment truth: with the class default now equal to
  the expected value, the `_model` pin no longer catches a dropped `cfg.model` forward —
  the `_pool is DEFAULT_POOL` / `_tools == ""` pins still do. Rewrite the comment to say
  the model pin documents the Sonnet lock (not the forwarding guard).

## Task graph

| Task | What | Depends on | Parallel |
|---|---|---|---|
| 1 | Sonnet 5 on reasoning surfaces + test pins | — | [P] |
| 2 | `libs/vision/route.py` pure route fn | — | [P] |
| 3 | `DocumentReaderService` dynamic order + escalation + provider | 2 | |
| 4 | Guard pure half: verdict, model, trail, gate, status line | — | [P] |
| 5 | Repo lookup + `lab/007` index migration | 4 | |
| 6 | Service wiring: guard in `record()`, reply naming, capture attribution | 4, 5 | |
| 7 | `call_bot/022` DROP migration + 6 seed sites | — | [P] |
| 8 | Knowledge-sync specs + full-suite/lint gate | 1–7 | |

---

### Task 1: Sonnet 5 on the reasoning surfaces

**Files:**
- Modify: `libs/llm/engine/normalizer_surface.py` (lines 17–23 import, 37, 84, 95, 106,
  119, 131 + builder docstrings)
- Modify: `libs/providers/vision.py:72` (comment only)
- Test: `tests/libs/llm/engine/test_normalizer_surface.py` (lines 42–47, 62, 91–107)
- Test: `tests/apps/potential/providers/test_normalizer_brain.py` (lines 16–20, 58–65, 85–88)
- Test: `tests/apps/potential/providers/test_normalizer_provider.py` (lines 1, 35–43)
- Modify (docstrings only): `tests/apps/potential/features/potential_pipeline/handlers/track_b/test_treatment_opus_injection_driftlock.py`,
  `tests/apps/potential/scenarios/test_treatment_opus_wiring_e2e.py`

**Interfaces:**
- Consumes: `MODEL_SONNET`, `MODEL_OPUS`, `ClaudeModel` from
  `libs.llm.engine.claude_process_manager` (unchanged).
- Produces: `build_normalizer_config` / `build_lab_operator_config` /
  `build_document_reader_config` all return `SurfaceConfig(model=MODEL_SONNET)`;
  `SurfaceConfig.model` default = `MODEL_SONNET`. Task 3 and Task 8 rely on this.

- [ ] **Step 1: flip the test pins (tests first).**

`tests/libs/llm/engine/test_normalizer_surface.py` — replace the two "opus" pin tests
and the manager-shape pin:

```python
def test_document_reader_config_uses_sonnet() -> None:
    from libs.llm.engine.claude_process_manager import MODEL_SONNET

    pool = ClaudePool("lab", asyncio.Semaphore(2))
    cfg = build_document_reader_config(brain_dir="/x", lab_pool=pool)
    # fix-2b §4.1: the Claude VISION manager runs Sonnet 5 (frontier vision).
    assert cfg.model == MODEL_SONNET
    assert cfg.surface is Surface.DOCUMENT_READER
    assert cfg.memory is False
```

In `test_lab_operator_config` (line 62): `assert cfg.model == "opus"` →

```python
    from libs.llm.engine.claude_process_manager import MODEL_SONNET

    assert cfg.model == MODEL_SONNET  # fix-2b §4.1 (owner 2026-07-07)
```

In `test_build_normalizer_config_shape_manager` (lines 92, 104): import and pin
`MODEL_SONNET` instead of `MODEL_OPUS`:

```python
    from libs.llm.engine.claude_process_manager import DENY_ALL_FS, MODEL_SONNET
    ...
    assert cfg.model == MODEL_SONNET
```

`tests/apps/potential/providers/test_normalizer_brain.py` — line 18: import
`MODEL_SONNET` instead of `MODEL_OPUS`; lines 58–63 and 85–86: pin `MODEL_SONNET` and
rewrite the comment per C11:

```python
    # fix-2b §4.1 (owner 2026-07-07): both manager surfaces run Sonnet 5.
    # NOTE: the model pin documents the Sonnet lock; it can no longer catch a
    # dropped cfg.model forward (the class default IS sonnet) — the _pool /
    # _tools pins below still guard the forwarding.
    assert mgr._model == MODEL_SONNET
    assert mgr._pool is DEFAULT_POOL
    assert mgr._tools == ""
```

`tests/apps/potential/providers/test_normalizer_provider.py` — docstring line 1 →
`"""TreatmentNormalizerProvider — treatment normalizer runs on Sonnet 5."""`; rename
`test_both_providers_wire_opus` → `test_both_providers_wire_sonnet`; line 36–43 comment
+ grep:

```python
def test_both_providers_wire_sonnet() -> None:
    # All normalization runs on Sonnet 5 (fix-2b §4.1, owner 2026-07-07; QA alone
    # stays Opus). The model choice lives in build_normalizer_config; assert (a)
    # the builder pins model=MODEL_SONNET and (b) BOTH providers construct via it
    # under the two conduit surfaces.
    builder_src = Path("libs/llm/engine/normalizer_surface.py").read_text()
    assert "def build_normalizer_config(" in builder_src
    assert "model=MODEL_SONNET" in builder_src
    assert "model=MODEL_OPUS" not in builder_src  # no surface here regressed to Opus

    prov_src = Path("apps/potential/providers/normalizer.py").read_text()
    assert prov_src.count("build_normalizer_config(") == 2
    assert "class NormalizerProvider" in prov_src
    assert "class TreatmentNormalizerProvider" in prov_src
    assert "Surface.MANAGER_ANALYSES" in prov_src
    assert "Surface.TREATMENT" in prov_src
```

Docstring-only updates (C1): in `test_treatment_opus_injection_driftlock.py` rename
`_OPUS_TYPE` → `_TREATMENT_MANAGER_TYPE` (all 4 uses) and reword the docstrings to
"the treatment manager" (drop "Opus"); in `test_treatment_opus_wiring_e2e.py` line 1 →
`"""E2E DI-wiring: treatment normalizer resolves to a distinct manager mock."""`.

- [ ] **Step 2: run — prove the red set.**

Run: `uv run pytest tests/libs/llm/engine/test_normalizer_surface.py tests/apps/potential/providers/test_normalizer_brain.py tests/apps/potential/providers/test_normalizer_provider.py tests/apps/potential/features/potential_pipeline/handlers/track_b/test_treatment_opus_injection_driftlock.py -q`
Expected: FAIL ×2 — `test_document_reader_config_uses_sonnet` and
`test_lab_operator_config` (those two builders still carry the `"opus"` literal).
Everything else PASSES already: the normalizer pins are satisfied by the working-tree
TEMP edit (line 131 `model=MODEL_SONNET`), and `test_both_providers_wire_sonnet`'s
grep finds `model=MODEL_SONNET` on that same line while `model=MODEL_OPUS` (with the
`=`) appears nowhere in the file. If the red set is not exactly these two, STOP and
re-read. (Baseline proven at Plan: the ORIGINAL pins run `4 failed, 15 passed` —
pytest 2026-07-08.)

- [ ] **Step 3: implement in `libs/llm/engine/normalizer_surface.py`.**

Line 17–23: drop `MODEL_OPUS` from the import (it becomes unused).
Line 37: `model: ClaudeModel = "sonnet"` → `model: ClaudeModel = MODEL_SONNET`
(greppability only — same value).
Line 84 (`build_document_reader_config`):

```python
        model=MODEL_SONNET,  # fix-2b §4.1: Sonnet 5 frontier vision (passports)
```

Line 106 (`build_lab_operator_config`):

```python
        model=MODEL_SONNET,  # fix-2b §4.1 (owner 2026-07-07)
```

Line 131 (`build_normalizer_config`) — rewrite the TEMP comment, SAME value:

```python
        model=MODEL_SONNET,  # fix-2b §4.1 (owner 2026-07-07): Sonnet 5 on the
        # reasoning surfaces; escape hatch = revert THIS builder to MODEL_OPUS
        # if per-surface acceptance shows a quality drop
```

Docstrings: `build_lab_operator_config` "Opus text-reasoning" → "Sonnet 5
text-reasoning (fix-2b §4.1)"; `build_normalizer_config` "Opus text reasoning" →
"Sonnet 5 text reasoning (fix-2b §4.1)".
`libs/providers/vision.py:72`: `# opus — vision reads photos / multi-page PDFs` →
`# sonnet — fix-2b §4.1: Claude-side vision runs Sonnet 5`.

- [ ] **Step 4: run — all green, QA pin intact.**

Run: `uv run pytest tests/libs/llm/engine/ tests/apps/potential/providers/ tests/apps/qa/providers/test_qa_provider_model.py tests/apps/potential/features/potential_pipeline/handlers/track_b/test_treatment_opus_injection_driftlock.py -q`
Expected: ALL PASS (incl. `test_qa_process_manager_runs_on_opus`).

- [ ] **Step 5: lint + commit (stage and commit in SEPARATE Bash calls).**

Run `/lint`-equivalent on touched files: `uv run ruff check <files> && uv run mypy <files>`.
Commit message: `feat(fix-2b): Sonnet 5 on the Claude reasoning surfaces (§4.1)`.

**DoD:** the 4 previously-red tests are green with Sonnet pins; `grep -rn "model=\"opus\"\|model='opus'" libs/ apps/` returns ONLY `apps/qa/providers/qa_provider.py`
(via `MODEL_OPUS`) — i.e. zero bare-literal hits; working tree no longer carries an
uncommitted `normalizer_surface.py` diff.
**Risk/rollback:** per-surface escape hatch = revert ONE builder line to `MODEL_OPUS`
(one-line revert, test pin flips with it). Live Sonnet quality on lab-operator +
treatment is verified at Execute acceptance (design §4.1), not by this task.

---

### Task 2: pure vision route function

**Files:**
- Create: `libs/vision/route.py`
- Test: `tests/libs/vision/test_route.py` (new)

**Interfaces:**
- Consumes: `FileCategory`, `LlmProvider`, `Surface` from `libs.models.enums`.
- Produces (Task 3 relies on these exact names):
  `route_vision_read(*, mime: str, category: FileCategory, surface: Surface) -> VisionRoute`;
  `VisionRoute(primary: LlmProvider, rule: RouteRule)` frozen dataclass with property
  `fallback: LlmProvider`; `RouteRule` StrEnum members `VIDEO`, `KNOWN_PASSPORT`,
  `KNOWN_FORM_LIKE`, `MANAGER_SURFACE`, `DEFAULT_SURFACE`.

- [ ] **Step 1: write the failing tests** — `tests/libs/vision/test_route.py`:

```python
"""Precedence table for the per-read vision route (fix-2b §4.2) — pure unit."""

import pytest

from libs.models.enums import FileCategory, LlmProvider, Surface
from libs.vision.route import RouteRule, VisionRoute, route_vision_read


@pytest.mark.parametrize(
    ("mime", "category", "surface", "primary", "rule"),
    [
        # rule 1: video mime → Gemini ALWAYS (beats label AND surface)
        (
            "video/mp4",
            FileCategory.PASSPORT,
            Surface.MANAGER_ANALYSES,
            LlmProvider.GEMINI,
            RouteRule.VIDEO,
        ),
        (
            "video/quicktime",
            FileCategory.UNCLASSIFIED,
            Surface.LAB_OPERATOR,
            LlmProvider.GEMINI,
            RouteRule.VIDEO,
        ),
        # rule 2: a KNOWN passport label → Claude on ANY surface
        (
            "image/jpeg",
            FileCategory.PASSPORT,
            Surface.LAB_OPERATOR,
            LlmProvider.CLAUDE,
            RouteRule.KNOWN_PASSPORT,
        ),
        (
            "application/pdf",
            FileCategory.PASSPORT,
            Surface.DOCTOR_OPERATOR,
            LlmProvider.CLAUDE,
            RouteRule.KNOWN_PASSPORT,
        ),
        # rule 3: known form-like labels → Gemini even on the manager surface
        (
            "image/jpeg",
            FileCategory.ANALYSIS_FORM,
            Surface.MANAGER_ANALYSES,
            LlmProvider.GEMINI,
            RouteRule.KNOWN_FORM_LIKE,
        ),
        (
            "application/pdf",
            FileCategory.CONCLUSION,
            Surface.MANAGER_ANALYSES,
            LlmProvider.GEMINI,
            RouteRule.KNOWN_FORM_LIKE,
        ),
        (
            "image/jpeg",
            FileCategory.ULTRASOUND_VIDEO,  # a PHOTO of a УЗИ form
            Surface.LAB_OPERATOR,
            LlmProvider.GEMINI,
            RouteRule.KNOWN_FORM_LIKE,
        ),
        (
            "image/jpeg",
            FileCategory.SCREENSHOT,
            Surface.MANAGER_ANALYSES,
            LlmProvider.GEMINI,
            RouteRule.KNOWN_FORM_LIKE,
        ),
        (
            "image/jpeg",
            FileCategory.RECEIPT,
            Surface.MANAGER_ANALYSES,
            LlmProvider.GEMINI,
            RouteRule.KNOWN_FORM_LIKE,
        ),
        # rule 4: no usable label — route by surface (the classifier-race window)
        (
            "image/jpeg",
            FileCategory.UNCLASSIFIED,
            Surface.MANAGER_ANALYSES,
            LlmProvider.CLAUDE,
            RouteRule.MANAGER_SURFACE,
        ),
        (
            "image/jpeg",
            FileCategory.OTHER,
            Surface.MANAGER_ANALYSES,
            LlmProvider.CLAUDE,
            RouteRule.MANAGER_SURFACE,
        ),
        (
            "image/jpeg",
            FileCategory.UNCLASSIFIED,
            Surface.LAB_OPERATOR,
            LlmProvider.GEMINI,
            RouteRule.DEFAULT_SURFACE,
        ),
        (
            "application/pdf",
            FileCategory.OTHER,
            Surface.DOCTOR_OPERATOR,
            LlmProvider.GEMINI,
            RouteRule.DEFAULT_SURFACE,
        ),
    ],
)
def test_route_precedence(
    mime: str,
    category: FileCategory,
    surface: Surface,
    primary: LlmProvider,
    rule: RouteRule,
) -> None:
    route = route_vision_read(mime=mime, category=category, surface=surface)
    assert route.primary is primary
    assert route.rule is rule


def test_fallback_is_always_the_other_reader() -> None:
    gem = VisionRoute(primary=LlmProvider.GEMINI, rule=RouteRule.VIDEO)
    cla = VisionRoute(primary=LlmProvider.CLAUDE, rule=RouteRule.KNOWN_PASSPORT)
    assert gem.fallback is LlmProvider.CLAUDE
    assert cla.fallback is LlmProvider.GEMINI


def test_route_total_over_category_and_surface() -> None:
    # C9 totality: a new FileCategory / Surface member can never fall through.
    for category in FileCategory:
        for surface in Surface:
            for mime in ("image/jpeg", "video/mp4", "application/octet-stream"):
                route = route_vision_read(
                    mime=mime, category=category, surface=surface
                )
                assert isinstance(route, VisionRoute)
                assert route.fallback is not route.primary
```

- [ ] **Step 2: run — expect ImportError.**

Run: `uv run pytest tests/libs/vision/test_route.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'libs.vision.route'`
(new-module case — trivially red).

- [ ] **Step 3: implement `libs/vision/route.py`:**

```python
"""Per-read vision routing (fix-2b §4.2) — a pure precedence table.

CODE decides which eye reads a file (foundation §1 AI/code split): never a
model-supplied hint, never the async classifier label ALONE (it is written
fire-and-forget AFTER capture, so a fresh file is usually still UNCLASSIFIED —
the race is why rule 4 falls back to the SURFACE). The other reader is always
the fallback (`VisionRoute.fallback`).

Precedence (top wins):
1. video mime → Gemini (only Gemini reads video natively; Claude keeps the
   ffmpeg-montage fallback);
2. a KNOWN passport label → Claude on any surface (frontier vision for MRZ);
3. known form-like labels → Gemini (cheap bulk vision, off the $200/mo pool);
4. no usable label → by surface: manager dialog → Claude (passports arrive
   there), everything else → Gemini.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from libs.models.enums import FileCategory, LlmProvider, Surface

# Labels that mean "a bulk document" — stay on cheap Gemini vision even when
# attached on the manager surface. ULTRASOUND_VIDEO here covers a PHOTO of a
# УЗИ form carrying that label — an actual video/* mime is caught by rule 1.
_FORM_LIKE: frozenset[FileCategory] = frozenset(
    {
        FileCategory.ANALYSIS_FORM,
        FileCategory.CONCLUSION,
        FileCategory.ULTRASOUND_VIDEO,
        FileCategory.SCREENSHOT,
        FileCategory.RECEIPT,
    }
)


class RouteRule(StrEnum):
    """WHICH precedence rule fired — logged so any read is reconstructable."""

    VIDEO = "video"
    KNOWN_PASSPORT = "known_passport"
    KNOWN_FORM_LIKE = "known_form_like"
    MANAGER_SURFACE = "manager_surface"
    DEFAULT_SURFACE = "default_surface"


@dataclass(frozen=True, slots=True)
class VisionRoute:
    primary: LlmProvider
    rule: RouteRule

    @property
    def fallback(self) -> LlmProvider:
        return (
            LlmProvider.CLAUDE
            if self.primary is LlmProvider.GEMINI
            else LlmProvider.GEMINI
        )


def route_vision_read(
    *, mime: str, category: FileCategory, surface: Surface
) -> VisionRoute:
    if mime.startswith("video/"):
        return VisionRoute(primary=LlmProvider.GEMINI, rule=RouteRule.VIDEO)
    if category is FileCategory.PASSPORT:
        return VisionRoute(
            primary=LlmProvider.CLAUDE, rule=RouteRule.KNOWN_PASSPORT
        )
    if category in _FORM_LIKE:
        return VisionRoute(
            primary=LlmProvider.GEMINI, rule=RouteRule.KNOWN_FORM_LIKE
        )
    if surface is Surface.MANAGER_ANALYSES:
        return VisionRoute(
            primary=LlmProvider.CLAUDE, rule=RouteRule.MANAGER_SURFACE
        )
    return VisionRoute(primary=LlmProvider.GEMINI, rule=RouteRule.DEFAULT_SURFACE)
```

- [ ] **Step 4: run — expect PASS.**

Run: `uv run pytest tests/libs/vision/test_route.py -q`
Expected: ALL PASS.

- [ ] **Step 5: lint + commit.**

Commit message: `feat(fix-2b): pure per-read vision route (§4.2 precedence table)`.

**DoD:** the precedence table + totality tests pass; `route_vision_read` has no I/O and
no imports outside `libs.models.enums`/stdlib.
**Risk/rollback:** none (new pure module, unused until Task 3).

---

### Task 3: DocumentReaderService — dynamic reader order + generalized escalation

**Files:**
- Modify: `libs/llm/engine/document_reader.py` (docstring; `__slots__`/ctor 142–160;
  `read()` 162–269)
- Modify: `libs/providers/vision.py` (construction 50–87 + docstring)
- Modify: `libs/vision/claude_reader.py:1-10` (docstring: "Opus" → "Sonnet 5", "reached
  only when Gemini primary…" → "reached per the route")
- Modify: `tests/libs/llm/engine/test_document_reader.py` (8 construction sites + new
  tests; docstring of `tests/libs/vision/test_claude_reader.py:1` "Opus path" →
  "Claude path")

**Interfaces:**
- Consumes: `route_vision_read`/`VisionRoute`/`RouteRule` (Task 2), `LlmProvider`,
  `VisionErrorSource`, existing `VisionReader` port.
- Produces: `DocumentReaderService(*, gemini: VisionReader, claude: VisionReader,
  files_repo, redis=None, escalator=None)` — the ctor keyword names change from
  `primary=`/`fallback=` to `gemini=`/`claude=`. `read()` signature UNCHANGED.

- [ ] **Step 1: write the failing tests** — append to
`tests/libs/llm/engine/test_document_reader.py` (they fail on the old ctor with
`TypeError: unexpected keyword argument 'gemini'`):

```python
# ---- fix-2b §4.2: per-read routing -----------------------------------------


async def test_known_passport_label_reads_claude_first() -> None:
    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record(
        category=FileCategory.PASSPORT
    )
    gemini = _reader(DocumentFacts(doc_type="analysis_form", parse_ok=True))
    claude = _reader(DocumentFacts(doc_type="passport", parse_ok=True))
    svc = DocumentReaderService(gemini=gemini, claude=claude, files_repo=files)
    facts = await svc.read(
        telegram_id=1, prompt="x", file_id="F", surface=Surface.LAB_OPERATOR
    )
    assert facts.doc_type == "passport"
    gemini.read.assert_not_awaited()


async def test_manager_surface_unclassified_reads_claude_first() -> None:
    # The acceptance regression (contact 27): a FRESH still-unclassified photo
    # attached in the producer dialog must hit Claude first, label race or not.
    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record()  # UNCLASSIFIED
    gemini = _reader(DocumentFacts(doc_type="analysis_form", parse_ok=True))
    claude = _reader(DocumentFacts(doc_type="passport", parse_ok=True))
    svc = DocumentReaderService(gemini=gemini, claude=claude, files_repo=files)
    facts = await svc.read(
        telegram_id=1, prompt="x", file_id="F", surface=Surface.MANAGER_ANALYSES
    )
    assert facts.doc_type == "passport"
    gemini.read.assert_not_awaited()


async def test_video_reads_gemini_first_even_on_manager_surface() -> None:
    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record(mime="video/mp4")
    gemini = _reader(DocumentFacts(doc_type="ultrasound", parse_ok=True))
    claude = _reader(DocumentFacts(doc_type="unreadable"))
    svc = DocumentReaderService(gemini=gemini, claude=claude, files_repo=files)
    facts = await svc.read(
        telegram_id=1, prompt="x", file_id="F", surface=Surface.MANAGER_ANALYSES
    )
    assert facts.doc_type == "ultrasound"
    claude.read.assert_not_awaited()


async def test_claude_primary_falls_back_to_gemini() -> None:
    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record(
        category=FileCategory.PASSPORT
    )
    gemini = _reader(DocumentFacts(doc_type="passport", parse_ok=True))
    claude = _reader(DocumentFacts(doc_type="unreadable"))
    svc = DocumentReaderService(gemini=gemini, claude=claude, files_repo=files)
    facts = await svc.read(
        telegram_id=1, prompt="x", file_id="F", surface=Surface.LAB_OPERATOR
    )
    assert facts.doc_type == "passport"
    gemini.read.assert_awaited_once()


async def test_degradation_page_names_actual_primary_claude() -> None:
    # Claude primary infra-fails, Gemini fallback reads it → ONE throttled
    # ERROR on the CLAUDE axis, line names the actual roles.
    from libs.llm.engine.document_reader import InfraErrorCause
    from libs.vision.escalation import VisionEscalator

    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record(
        category=FileCategory.PASSPORT
    )
    redis = _fake_redis()
    svc = DocumentReaderService(
        gemini=_reader(DocumentFacts(doc_type="passport", parse_ok=True)),
        claude=_reader(
            DocumentFacts.unreadable(cause=InfraErrorCause.CLAUDE_STREAM)
        ),
        files_repo=files,
        redis=redis,
        escalator=VisionEscalator(redis),
    )
    with structlog.testing.capture_logs() as logs:
        out = await svc.read(
            telegram_id=1, prompt="p", file_id="F", surface=Surface.LAB_OPERATOR
        )
    assert out.doc_type == "passport"
    errors = [e for e in logs if e["log_level"] == "error"]
    assert len(errors) == 1
    assert "degraded" in str(errors[0])
    assert "claude" in str(errors[0])
    assert await redis.get("vision:err:claude:claude_stream") is not None


async def test_double_page_invariant_holds_for_claude_primary_order() -> None:
    # Both eyes down on the Claude-primary route → exactly ONE combined ERROR,
    # claude:{cause} axis (CREDIT is serious regardless of position).
    from libs.llm.engine.document_reader import InfraErrorCause
    from libs.vision.escalation import VisionEscalator

    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record(
        category=FileCategory.PASSPORT
    )
    redis = _fake_redis()
    svc = DocumentReaderService(
        gemini=_reader(DocumentFacts.unreadable(cause=InfraErrorCause.GEMINI_API)),
        claude=_reader(DocumentFacts.unreadable(cause=InfraErrorCause.CREDIT)),
        files_repo=files,
        redis=redis,
        escalator=VisionEscalator(redis),
    )
    with structlog.testing.capture_logs() as logs:
        await svc.read(
            telegram_id=1, prompt="p", file_id="F", surface=Surface.LAB_OPERATOR
        )
    errors = [e for e in logs if e["log_level"] == "error"]
    assert len(errors) == 1
    assert "document not read" in str(errors[0])
    assert await redis.get("vision:err:claude:credit") is not None


async def test_started_log_carries_route_and_rule() -> None:
    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record()  # UNCLASSIFIED, image
    svc = DocumentReaderService(
        gemini=_reader(DocumentFacts(doc_type="analysis_form", parse_ok=True)),
        claude=_reader(DocumentFacts(doc_type="unreadable")),
        files_repo=files,
    )
    with structlog.testing.capture_logs() as logs:
        await svc.read(
            telegram_id=1, prompt="x", file_id="F", surface=Surface.LAB_OPERATOR
        )
    started = [e for e in logs if e["event"] == "document_read_started"]
    assert started and started[0]["route"] == "gemini"
    assert started[0]["rule"] == "default_surface"
    assert started[0]["file_id"] == "F"
```

- [ ] **Step 2: run — expect the new tests to FAIL** (`TypeError: … unexpected keyword
argument 'gemini'`) and the OLD suite still green:
`uv run pytest tests/libs/llm/engine/test_document_reader.py -q` →
7 failed (the new ones), rest passed.

- [ ] **Step 3: implement.**

`libs/llm/engine/document_reader.py`:

1. Imports: add
   `from libs.models.enums import LlmProvider` (move `Surface` import out of
   TYPE_CHECKING is NOT needed — keep as is) and
   `from libs.vision.route import route_vision_read` (runtime import — the route is
   called in `read()`); `from libs.vision.errors import InfraErrorCause,
   VisionErrorSource` already present.
2. Module-level map next to `_CLAUDE_CAUSES`:

```python
_SOURCE_OF: dict[LlmProvider, VisionErrorSource] = {
    LlmProvider.GEMINI: VisionErrorSource.GEMINI,
    LlmProvider.CLAUDE: VisionErrorSource.CLAUDE,
}
```

3. Class: `__slots__ = ("_claude", "_escalator", "_files_repo", "_gemini", "_redis")`;
   ctor takes `*, gemini: VisionReader, claude: VisionReader, files_repo, redis=None,
   escalator=None`; class + module docstrings reworded: the service resolves the reader
   ORDER per file via `route_vision_read` (mime → known label → surface); Claude-side
   vision runs Sonnet 5; drop "Gemini-primary" claims.
4. `read()` — replace the entry-time started log and the fixed primary/fallback with:

```python
        # (kill-switch and file-resolution guards unchanged, up to `ref = FileRef(…)`)
        route = route_vision_read(
            mime=ref.mime, category=record.category, surface=surface
        )
        primary_reader, fallback_reader = (
            (self._gemini, self._claude)
            if route.primary is LlmProvider.GEMINI
            else (self._claude, self._gemini)
        )
        # Moved AFTER resolution so the chosen route is on the event (C4);
        # the earlier failure paths each emit their own explicit event.
        logger.info(
            "document_read_started",
            tid=telegram_id,
            surface=surface,
            file_id=file_id,
            route=route.primary.value,
            rule=route.rule.value,
        )
        primary_facts = await primary_reader.read(
            ref=ref,
            prompt=prompt,
            telegram_id=telegram_id,
            contact_id=record.contact_id,
            surface=surface,
        )
        facts = primary_facts
        if facts.doc_type == UNREADABLE:
            logger.warning(
                "vision_fallback",
                tid=telegram_id,
                surface=surface,
                route=route.primary.value,
            )
            facts = await fallback_reader.read(
                ref=ref,
                prompt=prompt,
                telegram_id=telegram_id,
                contact_id=record.contact_id,
                surface=surface,
            )
            if facts.doc_type != UNREADABLE and primary_facts.infra_error is not None:
                # Taxonomy case 1: the PRIMARY infra-failed but the fallback
                # read it — one throttled degradation page naming actual roles.
                await self._escalate(
                    source=_SOURCE_OF[route.primary],
                    cause=primary_facts.infra_error,
                    line=(
                        f"vision degraded: {route.primary}"
                        f" {primary_facts.infra_error}, running on the"
                        f" {route.fallback} fallback"
                        f" (surface={surface}, contact={record.contact_id},"
                        f" file={file_id})"
                    ),
                )
        if facts.doc_type == UNREADABLE:
            p_cause = primary_facts.infra_error
            f_cause = facts.infra_error
            if p_cause is not None or f_cause is not None:
                # Taxonomy cases 2+3, PROVIDER-keyed (C5, position-independent):
                # the Claude-side cause wins the claude:{cause} axis when it is
                # "serious → immediately" (credit/auth/stream — all of them);
                # else page on the Gemini-side cause. Reduces exactly to the
                # old behavior for the Gemini-primary order (test-pinned).
                if route.primary is LlmProvider.GEMINI:
                    gemini_cause, claude_cause = p_cause, f_cause
                else:
                    gemini_cause, claude_cause = f_cause, p_cause
                if claude_cause is not None and claude_cause in _CLAUDE_CAUSES:
                    source, cause = VisionErrorSource.CLAUDE, claude_cause
                else:
                    known = gemini_cause or claude_cause
                    assert known is not None  # guarded above
                    source, cause = VisionErrorSource.GEMINI, known
                await self._escalate(
                    source=source,
                    cause=cause,
                    line=(
                        f"document not read: Gemini={gemini_cause},"
                        f" Claude={claude_cause}"
                        f" (surface={surface}, contact={record.contact_id},"
                        f" file={file_id})"
                    ),
                )
                return facts
            # Taxonomy case 4 unchanged (business unreadable → WARNING).
```

The rest of `read()` (dead-letter warning, completed log) is unchanged.

`libs/providers/vision.py`: rename locals (`primary` → `gemini_reader`, `fallback` →
`claude_reader`), construct `DocumentReaderService(gemini=gemini_reader,
claude=claude_reader, files_repo=…, redis=…, escalator=…)`; docstring: the service
routes per read (mime → label → surface, fix-2b §4.2) — drop "primary/fallback"
wording; the `ClaudeVisionReader` comment "the old provider's build" now says the
Claude eye (Sonnet 5) montages video and reads passports first on the manager route.

`tests/libs/llm/engine/test_document_reader.py`: mechanical kwarg rename at the 8
existing construction sites (lines 157, 174, 185, 202, 216, 288, 346, 378):
`primary=X, fallback=Y` → `gemini=X, claude=Y` (every existing test's record routes
Gemini-primary — UNCLASSIFIED/image or pdf on LAB_OPERATOR — so semantics are
preserved); `_svc_with_escalation(primary_facts, fallback_facts)` params rename to
`(gemini_facts, claude_facts)`.

`libs/vision/claude_reader.py` + `tests/libs/vision/test_claude_reader.py`: docstring
sweep only ("Opus" → "Sonnet 5", "reached only when the Gemini primary returns
unreadable" → "reached per the per-read route (fix-2b §4.2)").

- [ ] **Step 4: run the vision suites.**

Run: `uv run pytest tests/libs/llm/engine/ tests/libs/vision/ tests/libs/providers/ -q`
Expected: ALL PASS (old escalation pins + 7 new tests + provider resolution tests).

- [ ] **Step 5: lint + commit.**

Commit message: `feat(fix-2b): per-read vision routing + provider-keyed escalation (§4.2)`.

**DoD:** both orders proven: fallback fires each direction; degradation page names the
actual primary; ≤1 error per read pinned for BOTH orders; `document_read_started`
carries `route`/`rule`/`file_id`; grep
`grep -rn "primary=\|fallback=" libs/providers/vision.py` → no ctor-kwarg hits left.
**Risk/rollback:** revert = git revert of one commit (service keeps its external
`read()` contract, so callers never see the change). The wrong-but-parseable risk on
the GEMINI side (bulk forms) is deliberately unchanged (design §4.2).

---

### Task 4: guard pure half — verdict, model, trail fields, first gate, status line

**Files:**
- Modify: `apps/lab/models/enums.py` (FileVerdict)
- Create: `apps/lab/models/duplicate.py`
- Modify: `apps/lab/models/snapshot.py` (FileTrail)
- Modify: `apps/lab/services/slotting.py` (SlottingInput, `_with_trail`, `apply_slotting`)
- Modify: `apps/lab/features/board/templates.py` (`_STATUS_LINES`)
- Test: `tests/apps/lab/services/test_slotting.py` (gate tests AND the old-JSONB
  `FileTrail` parse test — all four new tests live here, see Step 4),
  `tests/apps/lab/features/board/test_intake_render.py` (status-line wording pin)

**Interfaces:**
- Produces (Tasks 5/6 rely on): `ForeignDuplicate(contact_id: int, display_name: str)`
  in `apps.lab.models.duplicate`; `FileVerdict.REJECTED_DUPLICATE_FOREIGN =
  "rejected_duplicate_foreign"`; `SlottingInput.duplicate_of: ForeignDuplicate | None
  = None`; `FileTrail.duplicate_of_contact_id: int | None` /
  `FileTrail.duplicate_of_name: str | None`.

- [ ] **Step 1: add the enum member FIRST** in `apps/lab/models/enums.py`:

```python
    # fix-2b §4.3 anti-fraud: byte-identical file already SLOTTED for another
    # girl (authority = lab_events(analysis_slotted), never files.contact_id).
    REJECTED_DUPLICATE_FOREIGN = "rejected_duplicate_foreign"
```

- [ ] **Step 2: run the coverage tests — prove the totality forcing.**

Run: `uv run pytest tests/apps/lab/features/board/test_intake_render.py -q`
Expected: FAIL — `test_status_line_has_uz_for_every_verdict` and
`test_status_line_has_ru_for_every_verdict` raise `KeyError:
<FileVerdict.REJECTED_DUPLICATE_FOREIGN…>` (the `_STATUS_LINES` dispatch is total by
test).

- [ ] **Step 3: add the status line** in `apps/lab/features/board/templates.py`
`_STATUS_LINES` (C7 wording, owner-approved shape from design §4.3):

```python
    FileVerdict.REJECTED_DUPLICATE_FOREIGN: lambda: _t(
        ru="⛔ Файл другой девушки", uz="⛔ Boshqa qizning fayli"
    ),
```

And add the explicit wording pin to
`tests/apps/lab/features/board/test_intake_render.py`:

```python
def test_rejected_duplicate_foreign_line_uz() -> None:
    _lang_var.set("uz")
    line = BoardTemplates.status_line(FileVerdict.REJECTED_DUPLICATE_FOREIGN)
    assert line == "⛔ Boshqa qizning fayli"
```

(Imports at that file's top already include `FileVerdict` and `_lang_var`.)

Run: `uv run pytest tests/apps/lab/features/board/ -q` → ALL PASS.

- [ ] **Step 4: write the failing gate tests** — append to
`tests/apps/lab/services/test_slotting.py`:

```python
def test_foreign_duplicate_rejected_first_even_when_unreadable() -> None:
    # fix-2b §4.3: the guard is the FIRST gate — byte-deterministic, so not
    # even `unreadable` may shadow it. Trail carries the other girl.
    from apps.lab.models.duplicate import ForeignDuplicate

    snap, verdict = apply_slotting(
        _snap(),
        _input(
            unreadable=True,
            duplicate_of=ForeignDuplicate(contact_id=7, display_name="Karimova A"),
        ),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.REJECTED_DUPLICATE_FOREIGN
    entry = snap.trail[-1]
    assert entry.verdict is FileVerdict.REJECTED_DUPLICATE_FOREIGN
    assert entry.duplicate_of_contact_id == 7
    assert entry.duplicate_of_name == "Karimova A"
    assert all(not s.filled for s in snap.slots)


def test_foreign_duplicate_beats_video_gate() -> None:
    from apps.lab.models.duplicate import ForeignDuplicate

    snap, verdict = apply_slotting(
        _snap(),
        _input(
            is_ultrasound=None,
            form_date=None,
            duplicate_of=ForeignDuplicate(contact_id=9, display_name="X"),
        ),
        today=T,
        operator_id=1,
        now=NOW,
        file_kind="video",
    )
    assert verdict is FileVerdict.REJECTED_DUPLICATE_FOREIGN


def test_no_duplicate_flag_keeps_existing_behaviour() -> None:
    # duplicate_of defaults to None → the accepted path is untouched.
    item = next(s.panel_item for s in _snap().slots)
    snap, verdict = apply_slotting(
        _snap(),
        _input(
            decisions=[
                SlotDecision(panel_item=item, analysis_name="AMH", parameters=[])
            ]
        ),
        today=T,
        operator_id=1,
        now=NOW,
    )
    assert verdict is FileVerdict.ACCEPTED
    assert snap.trail[-1].duplicate_of_contact_id is None
    assert snap.trail[-1].duplicate_of_name is None


def test_old_trail_json_parses_without_duplicate_fields() -> None:
    # database.md §20: additive JSONB — a pre-fix-2b trail entry parses via
    # defaults (old snapshots must never brick the board).
    from apps.lab.models.snapshot import FileTrail

    entry = FileTrail.model_validate(
        {
            "file_id": "f",
            "verdict": "accepted",
            "form_date": None,
            "seen_description": "x",
            "processed_at": "2026-07-08T10:00:00+05:00",
        }
    )
    assert entry.duplicate_of_contact_id is None
    assert entry.duplicate_of_name is None
```

- [ ] **Step 5: run — expect FAIL** (`ModuleNotFoundError: apps.lab.models.duplicate`
for the first two; `TypeError: unexpected keyword argument 'duplicate_of'` once the
module exists; the parse test fails on missing attributes):
`uv run pytest tests/apps/lab/services/test_slotting.py -q`

- [ ] **Step 6: implement.**

`apps/lab/models/duplicate.py` (new):

```python
"""The cross-contact duplicate hit (fix-2b §4.3) — CODE-derived, never a model
arg. Produced by `LabRepository.foreign_slotted_contact`, consumed by the
`apply_slotting` first gate. Lives in models so the repository never imports
from services (layering: imports point down only)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ForeignDuplicate:
    contact_id: int
    display_name: str
```

`apps/lab/models/snapshot.py` — `FileTrail` gains (after `processed_at`):

```python
    # fix-2b §4.3: set when the verdict is REJECTED_DUPLICATE_FOREIGN — the
    # poller repaint re-renders the named warning idempotently. Additive —
    # old jsonb parses via the defaults (database.md §20).
    duplicate_of_contact_id: int | None = None
    duplicate_of_name: str | None = None
```

`apps/lab/services/slotting.py`:
1. Import: `from apps.lab.models.duplicate import ForeignDuplicate`.
2. `SlottingInput` gains (after `unreadable`):

```python
    # fix-2b §4.3: CODE-supplied by record() from the repo lookup — the file's
    # bytes are already SLOTTED for another girl. Checked as the FIRST gate:
    # byte-deterministic and independent of operator judgment, so no later
    # gate may shadow it.
    duplicate_of: ForeignDuplicate | None = None
```

3. `_with_trail` gains a `duplicate_of: ForeignDuplicate | None = None` keyword and
   writes the two fields into the `FileTrail` entry:

```python
    entry = FileTrail(
        file_id=file_id,
        verdict=verdict,
        form_date=form_date,
        seen_description=seen_description,
        processed_at=now,
        duplicate_of_contact_id=(
            duplicate_of.contact_id if duplicate_of is not None else None
        ),
        duplicate_of_name=(
            duplicate_of.display_name if duplicate_of is not None else None
        ),
    )
```

4. The `reject()` closure inside `apply_slotting` passes
   `duplicate_of=inp.duplicate_of` to `_with_trail` (the ACCEPTED tail call passes
   nothing — the guard rejected already if it was set). New FIRST gate before
   `if inp.unreadable:`:

```python
    if inp.duplicate_of is not None:
        # fix-2b §4.3 FIRST gate: the bytes are already accepted for another
        # girl — reject before any judgment-dependent gate.
        return reject(FileVerdict.REJECTED_DUPLICATE_FOREIGN)
```

- [ ] **Step 7: run — expect PASS** (`uv run pytest tests/apps/lab/services/test_slotting.py
tests/apps/lab/features/board/ -q`), then the full lab suite
(`uv run pytest tests/apps/lab/ -q`) — the property test
`test_apply_slotting_always_appends_exactly_one_trail_entry` and the J2/video suites
must stay green untouched.

- [ ] **Step 8: lint + commit.**

Commit message: `feat(fix-2b): REJECTED_DUPLICATE_FOREIGN — pure gate + trail + status line (§4.3)`.

**DoD:** new verdict is total over `_STATUS_LINES` (coverage tests green); gate is
first (proven vs `unreadable` AND vs the video gate); old trail JSON parses; all
pre-existing slotting tests untouched and green.
**Risk/rollback:** additive-only model changes; revert = one commit. The verdict value
is a persisted analytics key — never rename after ship.

---

### Task 5: repository lookup + `lab/007` index migration

**Files:**
- Modify: `apps/lab/repositories/lab_repo.py` (new method + import)
- Create: `db/migrations/lab/007_events_slotted_file_id_index.sql`
- Test: Create `tests/apps/lab/repositories/test_foreign_slotted_contact.py`

**Interfaces:**
- Consumes: `ForeignDuplicate` (Task 4).
- Produces (Task 6 relies on):
  `LabRepository.foreign_slotted_contact(*, content_hash: str, exclude_contact_id: int)
  -> ForeignDuplicate | None`.

- [ ] **Step 1: write the migration** —
`db/migrations/lab/007_events_slotted_file_id_index.sql`:

```sql
-- fix-2b §4.3: the cross-contact duplicate guard probes lab_events by the
-- slotted file id (payload->>'file_id'). Partial B-tree EXPRESSION index —
-- the query must repeat the exact expression (postgres-patterns §16 + the
-- expression-index rule). DDL proven on a live PG 2026-07-08 (rolled back).
CREATE INDEX IF NOT EXISTS idx_lab_events_slotted_file_id
    ON call_bot.lab_events ((payload->>'file_id'))
    WHERE event_type = 'analysis_slotted';
```

- [ ] **Step 2: write the failing repo tests** —
`tests/apps/lab/repositories/test_foreign_slotted_contact.py`:

```python
"""fix-2b §4.3 — the anti-fraud lookup against real PG: slotted-only authority."""

from collections.abc import AsyncIterator

import asyncpg
import pytest
import pytest_asyncio

from apps.lab.models.enums import LabProgram
from apps.lab.repositories.lab_repo import LabRepository
from libs.files.repo import FilesRepository
from libs.models.enums import FileCategory, FileSource
from tests.conftest import create_test_contact_pg

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


@pytest_asyncio.fixture(loop_scope="session")
async def cleanup_files(db_pool: asyncpg.Pool) -> AsyncIterator[None]:
    await db_pool.execute("DELETE FROM call_bot.files")
    yield
    await db_pool.execute("DELETE FROM call_bot.files")


async def _file_row(
    pool: asyncpg.Pool, *, tg_id: str, content_hash: str
) -> None:
    await FilesRepository(pool).insert(
        contact_id=None,  # lab capture is contact-less historically — the
        # lookup must NOT depend on files.contact_id (fork 2)
        category=FileCategory.UNCLASSIFIED,
        telegram_file_id=tg_id,
        content_hash=content_hash,
        mime="image/jpeg",
        size_bytes=1,
        source=FileSource.LAB,
        created_by=1,
    )


async def _slotted_send(
    pool: asyncpg.Pool, repo: LabRepository, *, contact_id: int | None, tg_id: str
) -> int:
    send_id = await repo.create_send(
        lab_id=1,
        program=LabProgram.DONOR,
        passport_file_id="p",
        contact_id=contact_id,
    )
    await pool.execute(
        "INSERT INTO call_bot.lab_events (send_id, event_type, payload) "
        "VALUES ($1, 'analysis_slotted', $2)",
        send_id,
        {"file_id": tg_id, "panel_item": "oak", "verdict": "accepted"},
    )
    return send_id


async def test_hit_names_the_other_girl(
    db_pool: asyncpg.Pool, cleanup_pg: None, cleanup_lab: None, cleanup_files: None
) -> None:
    repo = LabRepository(db_pool)
    girl_a = await create_test_contact_pg(db_pool, name="Karimova Aziza")
    await _file_row(db_pool, tg_id="TG_A", content_hash="H1")
    await _slotted_send(db_pool, repo, contact_id=girl_a.id, tg_id="TG_A")

    hit = await repo.foreign_slotted_contact(
        content_hash="H1", exclude_contact_id=girl_a.id + 1000
    )
    assert hit is not None
    assert hit.contact_id == girl_a.id
    assert hit.display_name == "Karimova Aziza"


async def test_same_girl_is_not_foreign(
    db_pool: asyncpg.Pool, cleanup_pg: None, cleanup_lab: None, cleanup_files: None
) -> None:
    repo = LabRepository(db_pool)
    girl_a = await create_test_contact_pg(db_pool, name="Karimova Aziza")
    await _file_row(db_pool, tg_id="TG_A", content_hash="H1")
    await _slotted_send(db_pool, repo, contact_id=girl_a.id, tg_id="TG_A")

    assert (
        await repo.foreign_slotted_contact(
            content_hash="H1", exclude_contact_id=girl_a.id
        )
        is None
    )


async def test_captured_but_never_slotted_is_not_foreign(
    db_pool: asyncpg.Pool, cleanup_pg: None, cleanup_lab: None, cleanup_files: None
) -> None:
    # fork 2: a file merely CAPTURED (or slotted-then-rejected) for another
    # girl never poisons the hash — only analysis_slotted counts.
    repo = LabRepository(db_pool)
    girl_a = await create_test_contact_pg(db_pool, name="A")
    await _file_row(db_pool, tg_id="TG_A", content_hash="H1")
    send_id = await repo.create_send(
        lab_id=1,
        program=LabProgram.DONOR,
        passport_file_id="p",
        contact_id=girl_a.id,
    )
    await db_pool.execute(
        "INSERT INTO call_bot.lab_events (send_id, event_type, payload) "
        "VALUES ($1, 'analysis_rejected', $2)",
        send_id,
        {"file_id": "TG_A", "verdict": "rejected_foreign"},
    )
    assert (
        await repo.foreign_slotted_contact(
            content_hash="H1", exclude_contact_id=999_999
        )
        is None
    )


async def test_contactless_send_is_not_foreign(
    db_pool: asyncpg.Pool, cleanup_pg: None, cleanup_lab: None, cleanup_files: None
) -> None:
    # A pre-1c send (contact_id NULL) can never accuse anyone.
    repo = LabRepository(db_pool)
    await _file_row(db_pool, tg_id="TG_A", content_hash="H1")
    await _slotted_send(db_pool, repo, contact_id=None, tg_id="TG_A")
    assert (
        await repo.foreign_slotted_contact(
            content_hash="H1", exclude_contact_id=999_999
        )
        is None
    )


async def test_newest_slotted_hit_wins(
    db_pool: asyncpg.Pool, cleanup_pg: None, cleanup_lab: None, cleanup_files: None
) -> None:
    repo = LabRepository(db_pool)
    girl_a = await create_test_contact_pg(db_pool, name="A First")
    girl_c = await create_test_contact_pg(db_pool, name="C Latest")
    await _file_row(db_pool, tg_id="TG_1", content_hash="H1")
    await _file_row(db_pool, tg_id="TG_2", content_hash="H1")
    await _slotted_send(db_pool, repo, contact_id=girl_a.id, tg_id="TG_1")
    await _slotted_send(db_pool, repo, contact_id=girl_c.id, tg_id="TG_2")

    hit = await repo.foreign_slotted_contact(
        content_hash="H1", exclude_contact_id=999_999
    )
    assert hit is not None
    assert hit.contact_id == girl_c.id  # newest lab_events row wins
```

- [ ] **Step 3: run — expect FAIL** (`AttributeError: 'LabRepository' object has no
attribute 'foreign_slotted_contact'`):
`uv run pytest tests/apps/lab/repositories/test_foreign_slotted_contact.py -q`
(If it SKIPs: bring up the test PG —
`docker compose -f deployment/dev/compose.test.yaml up -d`.)

- [ ] **Step 4: implement** in `apps/lab/repositories/lab_repo.py` (import
`ForeignDuplicate` from `apps.lab.models.duplicate`; place the method after
`manager_pseudonym`):

```python
    async def foreign_slotted_contact(
        self, *, content_hash: str, exclude_contact_id: int
    ) -> ForeignDuplicate | None:
        """fix-2b §4.3 anti-fraud authority: has a byte-identical file (same
        content_hash, ANY telegram_file_id) been SLOTTED as an analysis for a
        DIFFERENT girl? Authority = lab_events(analysis_slotted) joined to the
        send's contact — NEVER files.contact_id (fork 2: a wrongly-attached
        and rejected file must not poison its true owner). Newest hit wins.
        The contacts JOIN is plain SQL into call_bot.contacts (no cross-project
        import). Query repeats the idx_lab_events_slotted_file_id expression."""
        row = await self._pool.fetchrow(
            """
            SELECT ls.contact_id, c.name
            FROM call_bot.files f_sib
            JOIN call_bot.lab_events le
              ON le.event_type = 'analysis_slotted'
             AND le.payload->>'file_id' = f_sib.telegram_file_id
            JOIN call_bot.lab_sends ls ON ls.id = le.send_id
            JOIN call_bot.contacts c ON c.id = ls.contact_id
            WHERE f_sib.content_hash = $1
              AND f_sib.telegram_file_id IS NOT NULL
              AND ls.contact_id IS NOT NULL
              AND ls.contact_id <> $2
            ORDER BY le.id DESC
            LIMIT 1
            """,
            content_hash,
            exclude_contact_id,
        )
        if row is None:
            return None
        return ForeignDuplicate(
            contact_id=row["contact_id"], display_name=row["name"] or "—"
        )
```

(`display_name` falls back to `"—"` — `contacts.name` is nullable; the reply must
never render `None`.)

- [ ] **Step 5: run — expect PASS** (the fresh pytest session rebuilds the per-worker
template WITH `lab/007` — `tests/conftest.py:143-146`):
`uv run pytest tests/apps/lab/repositories/ -q`

- [ ] **Step 6: verify the index is used AND applied by the runner.**

Run (against the rebuilt worker template on :5433, or `bots_dev` after a local bot
start):
`psql bots_dev -c "SELECT indexname FROM pg_indexes WHERE schemaname='call_bot' AND indexname='idx_lab_events_slotted_file_id';"`
Expected: one row after the migration runner has run (`run_migrations` applies it on
the next `ENV=test` bot start; the TEST template applies it in the suite run — the
green Step 5 IS the runner evidence). Record whichever evidence you produced.

- [ ] **Step 7: lint + commit.**

Commit message: `feat(fix-2b): foreign_slotted_contact lookup + lab/007 partial expression index (§4.3)`.

**DoD:** five scenario tests green against real PG (hit · same-girl · captured-only ·
contactless · newest-wins); migration file applied by the suite's template rebuild.
**Risk/rollback:** index is `IF NOT EXISTS` and read-only; a bad index is fixed by a
NEW migration (never edit an applied one — database.md §18).

---

### Task 6: service wiring — guard in `record()`, named reply, capture attribution

**Files:**
- Modify: `apps/lab/services/lab_intake_service.py` (`record()` 149–216; capture block
  443–463; `file_reply` call sites 490, 612; new private helper)
- Modify: `apps/lab/features/board/intake_render.py` (`file_reply`)
- Test: `tests/apps/lab/services/test_lab_intake_service.py`,
  `tests/apps/lab/features/board/test_intake_render.py`

**Interfaces:**
- Consumes: `ForeignDuplicate` (Task 4), `foreign_slotted_contact` (Task 5),
  `FileTrail.duplicate_of_name` (Task 4).
- Produces: `file_reply(verdict, seen_description, duplicate_of_name: str | None = None)`;
  `analysis_rejected` payload gains `duplicate_of_contact_id` for this verdict.

- [ ] **Step 1: write the failing render test** — append to
`tests/apps/lab/features/board/test_intake_render.py`:

```python
def test_file_reply_names_the_other_girl_uz() -> None:
    _lang_var.set("uz")
    out = file_reply(
        FileVerdict.REJECTED_DUPLICATE_FOREIGN,
        "qon tahlili",
        duplicate_of_name="Karimova Aziza",
    )
    assert out.splitlines()[0] == "⛔ Boshqa qizning fayli: Karimova Aziza"
    assert out.splitlines()[1] == "qon tahlili"


def test_file_reply_without_name_is_unchanged() -> None:
    _lang_var.set("uz")
    out = file_reply(FileVerdict.ACCEPTED, "AMH")
    assert out.splitlines()[0] == "🟢 Qabul qilindi"
```

Run: `uv run pytest tests/apps/lab/features/board/test_intake_render.py -q`
Expected: FAIL — `TypeError: file_reply() got an unexpected keyword argument
'duplicate_of_name'`.

- [ ] **Step 2: implement `file_reply`** in
`apps/lab/features/board/intake_render.py`:

```python
def file_reply(
    verdict: FileVerdict,
    seen_description: str,
    duplicate_of_name: str | None = None,
) -> str:
    """Per-file reply = the code-set status line + the operator's UZ 'what I
    saw'. For REJECTED_DUPLICATE_FOREIGN the caller passes the OTHER girl's
    name (from the TRAIL fields, so the poller repaint renders it too)."""
    status = BoardTemplates.status_line(verdict)
    if duplicate_of_name:
        status = f"{status}: {duplicate_of_name}"
    if not seen_description:
        return status
    return f"{status}\n{seen_description}"
```

Both call sites in `apps/lab/services/lab_intake_service.py` (lines 490 and 612) become:

```python
    file_reply(
        trail.verdict, trail.seen_description, trail.duplicate_of_name
    )
```

Run: `uv run pytest tests/apps/lab/features/board/test_intake_render.py -q` → PASS.

- [ ] **Step 3: write the failing service tests** — append to
`tests/apps/lab/services/test_lab_intake_service.py`:

```python
async def test_record_rejects_foreign_duplicate_and_writes_payload(
    make_intake_service: Callable[..., Awaitable[Any]],
    db_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    # fix-2b §4.3 wiring: girl A's bytes already SLOTTED; the same bytes drop
    # into girl B's send → REJECTED_DUPLICATE_FOREIGN, trail names A, the
    # analysis_rejected event carries duplicate_of_contact_id.
    from libs.files.model import FileRecord
    from libs.models.enums import FileCategory, FileSource
    from tests.conftest import create_test_contact_pg

    svc, repo, _sid = await make_intake_service(LabProgram.DONOR)
    girl_a = await create_test_contact_pg(db_pool, name="Karimova Aziza")
    girl_b = await create_test_contact_pg(db_pool, name="Umarova Bibi")
    # A's slotted history: a REAL files row (the SQL joins call_bot.files) +
    # a slotted event on A's send.
    from libs.files.repo import FilesRepository

    await FilesRepository(db_pool).insert(
        contact_id=None,
        category=FileCategory.UNCLASSIFIED,
        telegram_file_id="TG_A",
        content_hash="H_FRAUD",
        mime="image/jpeg",
        size_bytes=1,
        source=FileSource.LAB,
        created_by=1,
    )
    send_a = await repo.create_send(
        lab_id=1,
        program=LabProgram.DONOR,
        passport_file_id="p",
        contact_id=girl_a.id,
    )
    await db_pool.execute(
        "INSERT INTO call_bot.lab_events (send_id, event_type, payload) "
        "VALUES ($1, 'analysis_slotted', $2)",
        send_a,
        {"file_id": "TG_A", "panel_item": "oak", "verdict": "accepted"},
    )
    # B's send + the CURRENT file: a fresh telegram_file_id, same bytes —
    # its hash comes from the (mocked) files repo lookup by file_id.
    send_b = await repo.create_send(
        lab_id=1,
        program=LabProgram.DONOR,
        passport_file_id="p",
        contact_id=girl_b.id,
    )
    await repo.set_snapshot(
        send_b, build_initial_snapshot(LabProgram.DONOR, "B")
    )
    svc._files.by_telegram_file_id.return_value = FileRecord(
        id=999,
        contact_id=None,
        category=FileCategory.UNCLASSIFIED,
        telegram_file_id="TG_NEW",
        gs_uri="gs://b/k",
        content_hash="H_FRAUD",
        mime="image/jpeg",
        size_bytes=1,
        source=FileSource.LAB,
        created_by=1,
    )
    out = await svc.record(
        send_id=send_b,
        inp=SlottingInput(
            file_id="TG_NEW",
            name_match=True,
            is_form=True,
            in_panel=True,
            form_date=None,
            decisions=[],
            seen_description="qon tahlili",
        ),
        operator_id=9,
    )
    assert out["verdict"] == "rejected_duplicate_foreign"
    snap = await repo.read_snapshot(send_b)
    assert snap.trail[-1].duplicate_of_contact_id == girl_a.id
    assert snap.trail[-1].duplicate_of_name == "Karimova Aziza"
    payload = await db_pool.fetchval(
        "SELECT payload FROM call_bot.lab_events "
        "WHERE send_id=$1 AND event_type='analysis_rejected' "
        "ORDER BY id DESC LIMIT 1",
        send_b,
    )
    assert payload["duplicate_of_contact_id"] == girl_a.id


async def test_record_guard_skips_loudly_without_contact(
    make_intake_service: Callable[..., Awaitable[Any]],
) -> None:
    # Pre-1c send (contact_id NULL): the guard skips with a WARNING and the
    # normal gates run — never blocks intake. make_intake_service creates the
    # send WITHOUT a contact, so every pre-existing record test already walks
    # this path; here we pin the log.
    import structlog

    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    item = (await repo.read_snapshot(sid)).slots[0].panel_item
    with structlog.testing.capture_logs() as logs:
        out = await svc.record(
            send_id=sid,
            inp=SlottingInput(
                file_id="f1",
                name_match=True,
                is_form=True,
                in_panel=True,
                form_date=None,
                decisions=[
                    SlotDecision(
                        panel_item=item, analysis_name="AMH", parameters=[]
                    )
                ],
                seen_description="AMH",
            ),
            operator_id=9,
        )
    assert out["verdict"] == FileVerdict.ACCEPTED.value
    skipped = [
        e for e in logs if e["event"] == "lab_duplicate_guard_skipped"
    ]
    assert skipped and skipped[0]["reason"] == "no_contact"


async def test_record_guard_skips_loudly_without_files_row(
    make_intake_service: Callable[..., Awaitable[Any]],
    db_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    import structlog

    from tests.conftest import create_test_contact_pg

    svc, repo, _sid = await make_intake_service(LabProgram.DONOR)
    girl = await create_test_contact_pg(db_pool, name="G")
    send_id = await repo.create_send(
        lab_id=1,
        program=LabProgram.DONOR,
        passport_file_id="p",
        contact_id=girl.id,
    )
    await repo.set_snapshot(
        send_id, build_initial_snapshot(LabProgram.DONOR, "G")
    )
    svc._files.by_telegram_file_id.return_value = None  # capture bug signal
    item = (await repo.read_snapshot(send_id)).slots[0].panel_item
    with structlog.testing.capture_logs() as logs:
        out = await svc.record(
            send_id=send_id,
            inp=SlottingInput(
                file_id="ghost",
                name_match=True,
                is_form=True,
                in_panel=True,
                form_date=None,
                decisions=[
                    SlotDecision(
                        panel_item=item, analysis_name="AMH", parameters=[]
                    )
                ],
                seen_description="AMH",
            ),
            operator_id=9,
        )
    assert out["verdict"] == FileVerdict.ACCEPTED.value
    skipped = [
        e for e in logs if e["event"] == "lab_duplicate_guard_skipped"
    ]
    assert skipped and skipped[0]["reason"] == "no_files_row"


async def test_intake_file_captures_with_send_contact_id(
    make_intake_service: Callable[..., Awaitable[Any]],
    db_pool: asyncpg.Pool,
    cleanup_pg: None,
) -> None:
    # fix-2b §4.3 attribution fix: capture carries the send's girl, not None.
    from tests.conftest import create_test_contact_pg

    svc, repo, _sid = await make_intake_service(LabProgram.DONOR)
    girl = await create_test_contact_pg(db_pool, name="G")
    send_id = await repo.create_send(
        lab_id=1,
        program=LabProgram.DONOR,
        passport_file_id="p",
        contact_id=girl.id,
    )
    await repo.set_snapshot(
        send_id, build_initial_snapshot(LabProgram.DONOR, "G")
    )
    _stub_operator_records_trail(svc, send_id)
    await svc.intake_file(
        send_id=send_id,
        file_id="f-cap",
        file_kind="photo",
        group_id=-100,
        thread_id=5,
        operator_id=9,
    )
    assert svc._capture.capture.await_count == 1
    assert (
        svc._capture.capture.call_args.kwargs["contact_id"] == girl.id
    )
```

NOTE for the executor: `_stub_operator_records_trail(svc, send_id)` — match the
existing helper's real signature in `tests/apps/lab/services/conftest.py` (it stubs
`svc._operator.send` to record a trail; read it before use — if it takes different
args, adapt the call, not the helper).

- [ ] **Step 4: run — expect FAIL** (guard not wired: first test's verdict is
`accepted`/`not_in_panel` instead of `rejected_duplicate_foreign`; log pins absent;
capture kwarg still None):
`uv run pytest tests/apps/lab/services/test_lab_intake_service.py -q`

- [ ] **Step 5: implement** in `apps/lab/services/lab_intake_service.py`.

Imports: `from apps.lab.models.duplicate import ForeignDuplicate`.

New private helper (place near `_send`):

```python
    async def _foreign_duplicate(
        self, send: LabSend | None, file_id: str
    ) -> ForeignDuplicate | None:
        """fix-2b §4.3: is this file byte-identical to one already SLOTTED for
        ANOTHER girl? Read-only; runs BEFORE the locked mutate. A missing
        prerequisite skips the guard LOUDLY (WARNING) — capture runs before
        the operator, so a missing files row signals a capture bug and must
        never block intake. No error-topic page — business signal (F4)."""
        if send is None or send.contact_id is None:
            logger.warning(
                "lab_duplicate_guard_skipped",
                reason="no_contact",
                file_id=file_id,
            )
            return None
        record = await self._files.by_telegram_file_id(file_id)
        if record is None:
            logger.warning(
                "lab_duplicate_guard_skipped",
                reason="no_files_row",
                file_id=file_id,
            )
            return None
        foreign = await self._repo.foreign_slotted_contact(
            content_hash=record.content_hash,
            exclude_contact_id=send.contact_id,
        )
        if foreign is not None:
            logger.info(
                "lab_duplicate_foreign_detected",
                send_id=send.id,
                contact_id=send.contact_id,
                duplicate_of_contact_id=foreign.contact_id,
                file_id=file_id,
            )
        return foreign
```

In `record()`, after the `lab_source` replace block (line ~166) and before `mutate`:

```python
        foreign = await self._foreign_duplicate(send, inp.file_id)
        if foreign is not None:
            inp = dataclasses.replace(inp, duplicate_of=foreign)
```

In `mutate`'s rejected branch, carry the id in the payload:

```python
            else:
                payload: dict[str, Any] = {
                    "file_id": inp.file_id,
                    "verdict": verdict.value,
                }
                if inp.duplicate_of is not None:
                    payload["duplicate_of_contact_id"] = (
                        inp.duplicate_of.contact_id
                    )
                events = [
                    (LabEventType.ANALYSIS_REJECTED, payload, operator_id)
                ]
```

Capture attribution (C6) — in `intake_file`, replace the capture call block
(lines ~449–458):

```python
                existing = await self._files.by_telegram_file_id(file_id)
                if existing is None:
                    # fix-2b §4.3 attribution: total-capture rows carry the
                    # send's girl (one PK fetch; None for a pre-1c send).
                    send_row = await self._repo.get(send_id)
                    await self._capture.capture(
                        local_path=capture_path,
                        file_id=file_id,
                        source=FileSource.LAB,
                        contact_id=(
                            send_row.contact_id if send_row is not None else None
                        ),
                        created_by=operator_id,
                        mime=mime,
                    )
```

- [ ] **Step 6: run — expect PASS**, full lab suite:
`uv run pytest tests/apps/lab/ -q` → ALL PASS (pre-existing record tests walk the
`no_contact` skip path and stay green).

- [ ] **Step 7: lint + commit.**

Commit message: `feat(fix-2b): cross-contact duplicate guard wired into record() + named reply + capture attribution (§4.3)`.

**DoD:** end-to-end service proof: foreign bytes → `rejected_duplicate_foreign` verdict
+ trail names the girl + event payload carries `duplicate_of_contact_id`; both skip
paths WARN with `reason=`; capture carries `contact_id`; the same girl's re-send stays
non-foreign (repo tests, Task 5).
**Risk/rollback:** guard is read-only pre-mutate — reverting the commit restores
today's behavior exactly; historical dev rows with `contact_id=None` only ever SKIP
the guard (never accuse).

---

### Task 7: sanitation migration `call_bot/022` + seed sweep

**Files:**
- Create: `db/migrations/call_bot/022_drop_lab_partners_topic_columns.sql`
- Modify: `tests/apps/lab/scenarios/conftest.py:104-113`,
  `tests/apps/lab/scenarios/test_lab_sweep_job.py:103-112`,
  `tests/apps/lab/repositories/test_lab_partners_repo.py:23-34`,
  `tests/apps/potential/services/test_identity_search.py:161-175`,
  `tests/apps/potential/scenarios/test_producer_dialog_e2e.py:60-70`,
  `others/acceptance/seed_lab.py:46-64`

**Interfaces:** none produced — pure schema + seed hygiene (deploy 2 of database.md
§19; deploy 1 = `1c3a6229` already stopped all reads).

- [ ] **Step 1: write the migration** —
`db/migrations/call_bot/022_drop_lab_partners_topic_columns.sql`:

```sql
-- fix-2b §4.4 (deploy 2 of database.md §19): code stopped READING
-- board_topic_id / general_topic_id in 1c3a6229 (deploy 1) — the board and
-- the girl-less Q&A live in the built-in General topic (thread 1) since
-- fix-2a. Safe: deployed prod predates lab_partners entirely (big-bang
-- unshipped). DDL proven on a live PG 2026-07-08 (rolled back).
ALTER TABLE call_bot.lab_partners
    DROP COLUMN IF EXISTS board_topic_id,
    DROP COLUMN IF EXISTS general_topic_id;
```

- [ ] **Step 2: run the seed-dependent suites UNCHANGED — prove they go red.**

Run: `uv run pytest tests/apps/lab/scenarios/ tests/apps/lab/repositories/test_lab_partners_repo.py tests/apps/potential/services/test_identity_search.py tests/apps/potential/scenarios/test_producer_dialog_e2e.py -q`
Expected: FAIL — `asyncpg.exceptions.UndefinedColumnError: column "board_topic_id" of
relation "lab_partners" does not exist` at every INSERT site (the session's template
rebuild applies 022; this red run IS the enumeration check — any seed site NOT listed
below that fails here must be added to Step 3).

- [ ] **Step 3: update the 6 seed sites (drop the columns + their VALUES).**

`tests/apps/lab/scenarios/conftest.py` (and the identical block in
`test_lab_sweep_job.py`):

```python
    await test_pool.execute(
        """
        INSERT INTO call_bot.lab_partners
            (id, name, language, group_id)
        OVERRIDING SYSTEM VALUE
        VALUES ($1, 'E2E Lab', 'uz', $2)
        """,
        LAB_ID,
        GROUP_ID,
    )
```

(in `test_lab_sweep_job.py` the literal name is `'Lab'`; keep it. Drop the now-unused
`BOARD_TOPIC_ID` argument/constant if nothing else uses it — grep the file.)

`tests/apps/lab/repositories/test_lab_partners_repo.py::_insert_partner`:

```python
        INSERT INTO call_bot.lab_partners
            (name, address, language, group_id, is_active)
        VALUES ($1, 'Ташкент, ул. Лаборатории 1', 'uz', -100500, $2)
        RETURNING id
```

`tests/apps/potential/services/test_identity_search.py` (both INSERTs):

```python
        INSERT INTO call_bot.lab_partners
            (name, address, language, group_id)
        VALUES ('Zilola', 'Ташкент', 'uz', -1) RETURNING id
```

```python
        INSERT INTO call_bot.lab_partners
            (name, language, group_id, is_active)
        VALUES ('Dead', 'uz', -2, false)
```

`tests/apps/potential/scenarios/test_producer_dialog_e2e.py::_seed_lab`:

```python
        INSERT INTO call_bot.lab_partners
            (name, address, language, group_id)
        VALUES ('Zilola', 'Ташкент', 'uz', -1001234567)
        RETURNING id
```

`others/acceptance/seed_lab.py`: drop `board_topic_id, general_topic_id` from the
INSERT (keep `(name, group_id, language, is_active)` + values `($1, $2, 'uz', true)`),
drop both columns from the verification SELECT on line 62, and delete the now-unused
`BOARD_TOPIC_ID` / `GENERAL_TOPIC_ID` constants (grep the file for other uses first).

**NOT touched (name-only, the guard's CONSTRUCTOR PARAM semantics):**
`libs/middleware/feature/topic_group_guard.py`, `tests/libs/middleware/test_topic_group_guard.py`,
`apps/lab/features/{board,dialog}/__init__.py` (pass `GENERAL_THREAD_ID`), and the
RETIRED comments in `apps/lab/config.py` / `apps/lab/repositories/lab_partners_repo.py`.

- [ ] **Step 4: run — expect PASS.**

Run: `uv run pytest tests/apps/lab/ tests/apps/potential/services/test_identity_search.py tests/apps/potential/scenarios/test_producer_dialog_e2e.py -q`
Expected: ALL PASS. Then the acceptance seed against the migrated dev DB:
`ENV=test uv run python others/acceptance/seed_lab.py` → prints the seeded lab row
WITHOUT topic columns (needs `run_migrations` to have applied 022 on `bots_dev` — start
the bot once or run `uv run python -m db.migrate` if that entrypoint exists; otherwise
note "seed verified at Execute acceptance" with the bot-start evidence).

- [ ] **Step 5: lint + commit.**

Commit message: `feat(fix-2b): drop lab_partners.board_topic_id/general_topic_id (mig 022, §4.4) + seed sweep`.

**DoD:** migration applies via the suite's template rebuild; every INSERT/seed site
green; `grep -rn "board_topic_id\|general_topic_id" --include="*.py" --include="*.sql"`
hits ONLY the NOT-touched list above + migrations 019/020/022 themselves.
**Risk/rollback:** the drop is prod-safe (prod has no lab_partners at all); a mistake is
fixed by a NEW forward migration.

---

### Task 8: knowledge-sync + full-suite gate

**Files (C8 list — every path verified to exist):**
- Modify: `docs/system/libs/vision/vision-capture.md` — the routing rule (mime → known
  label → surface precedence + the `RouteRule` names), ctor naming (`gemini=`/`claude=`),
  provider-keyed escalation, `document_read_started` fields, Claude-side vision on
  Sonnet 5.
- Modify: `docs/system/apps/lab/intake.md` — new verdict row (`rejected_duplicate_foreign`
  + UZ line), the guard flow (record() → foreign_slotted_contact → first gate → named
  reply), event payload key, capture attribution, model mentions (lab-operator +
  reader → Sonnet 5).
- Modify: `docs/system/apps/lab/lab-partners.md` — topic columns dropped (mig 022).
- Modify: `docs/system/apps/lab/logging-events.md` — register
  `lab_duplicate_foreign_detected` (INFO) + `lab_duplicate_guard_skipped` (WARNING).
- Modify: `docs/system/libs/llm/engine/surfaces.md` — model column: normalizer ×2,
  lab-operator, document-reader → Sonnet 5; QA stays Opus.
- Modify: `docs/system/apps/potential/llm-normalization.md` +
  `docs/system/apps/potential/normalizer/potential-normalizer-lifecycle.md` — Opus →
  Sonnet 5 mentions (incl. the `test_treatment_opus_wiring_e2e` reference wording).
- Modify: `docs/system/libs/llm/mcp/tools/read-file-service.md` — per-read routing.

- [ ] **Step 1: sync each spec.** For each file: grep it for `Opus`, `primary`,
`board_topic_id`, `verdict`; update ONLY statements this phase made stale; keep each
spec's own structure. Evidence per file: the changed line numbers.
- [ ] **Step 2: full suite.** Run: `uv run pytest tests/ -q`
Expected: ALL PASS (~5400 tests). Cross-cutting change (models + libs + two apps) →
the FULL run is mandatory, not the fast subset.
- [ ] **Step 3: lint gate.** Run `/lint` (ruff + mypy) on every file this phase touched.
Expected: clean.
- [ ] **Step 4: commit.**

Commit message: `docs(fix-2b): spec sync — routing, Sonnet surfaces, duplicate guard, lab_partners columns`.

**DoD:** every C8 spec matches shipped code; full `pytest tests/` green; lint clean.
**Risk/rollback:** docs-only.

---

## Live acceptance (at Execute, per design "Acceptance (own)" — record evidence)

1. §4.1 — producer dialog + one lab intake on LAB confirm Sonnet quality; `claude` CLI
   Usage shows the surfaces on Sonnet. Escape hatch: one-line per-builder revert.
2. §4.2 — passport photo via producer dialog logs `route=claude` + MRZ present; an
   analysis form + a УЗИ video via the lab topic log `route=gemini`; kill Gemini creds
   → passport unaffected, analyses degrade with ONE degradation page.
3. §4.3 — girl A's accepted form dropped into girl B's topic (fresh file_id, same
   bytes) → ⛔ reply naming A + `analysis_rejected` event with `duplicate_of_contact_id`;
   the same form back into A's NEW send → accepted/`DUPLICATE`.
4. §4.4 — `run_migrations` applies 022 on the dev DB; `seed_lab.py` runs green.

## Spec-coverage map

| Design requirement | Task(s) |
|---|---|
| §4.1 Sonnet on normalizer + lab-operator + document-reader; QA untouched; constants over literals; 4 red tests → green pins | 1 |
| §4.1 TEMP-edit protocol (rewrite comment, one commit, no red state) | 1 |
| §4.2 routing rule (mime → label → surface), pure fn in `libs/vision/` | 2 |
| §4.2 dynamic ctor + per-read order + escalation generalization + `route=` log | 3 |
| §4.2 tests: precedence table, both orders, double-page re-pin, regression cases | 2, 3 |
| §4.3 verdict + status line + coverage test | 4 |
| §4.3 `SlottingInput.duplicate_of` + first gate + trail fields | 4 |
| §4.3 repo lookup (slotted-only authority) + mig `lab/007` | 5 |
| §4.3 record() wiring + event payload + named reply (both call sites) + logging | 6 |
| §4.3 capture attribution (`contact_id=send.contact_id`) | 6 |
| §4.4 mig `call_bot/022` + 6 seed sites + name-only sites untouched | 7 |
| §6 knowledge-sync (extended list C8) | 8 |
| §5 grill mitigations 2 (both-order re-pin) / 7 (seed enumeration by red run) | 3 / 7 |
| Per-item live acceptance | Execute checklist above |

No orphan requirement; no orphan task.

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every §4.x design decision maps to a task (coverage map);
  terminology (`ForeignDuplicate`, `RouteRule`, verdict value) consistent across tasks;
  fork 1/2 outcomes implemented as approved.
- [x] COMPLETENESS: PASS — every branch has a task+test: both reader orders, all 4
  route rules + totality, guard hit/skip×2/same-girl/captured-only/contactless/newest,
  old-JSONB parse, seed sites enumerated by a forced red run (Task 7 Step 2); clarify
  log C1–C11 all closed.
- [x] GRANULARITY: PASS — 8 tasks, each independently testable + rejectable, one commit
  each; no mega-task (Task 3 is the largest and is one file pair + its test file).
- [x] DEPENDENCY: PASS — graph is topological (2→3, 4→5→6); [P] tasks 1/2/4/7 touch
  disjoint files; the two-deploy migration rule is satisfied EXTERNALLY (deploy 1 =
  `1c3a6229`, this phase is deploy 2 — no in-phase split needed).
- [x] TESTABILITY: PASS — every task states the exact test file, run command, and
  expected FAIL/PASS output.
- [x] FRESH-EXECUTOR: PASS — every step names exact paths/lines, full code blocks, and
  the one external precondition (test-PG compose) with its command; the single
  fixture-signature unknown is flagged inline (Task 6 note) with the resolution rule.
- [x] SAFETY: PASS — per-task rollback lines; DDL is IF-EXISTS/IF-NOT-EXISTS and probed;
  no irreversible action before Execute acceptance; deploy explicitly out of scope.
- [x] RELOCATIONS: PASS — no file is moved or renamed (C1 explicitly DECIDES against
  renaming the two opus-named test files); repo-wide greps for `board_topic_id`,
  `file_reply(`, `DocumentReaderService(`, `"opus"` enumerated every touch point.
- [x] OBSERVABILITY: PASS — route/rule/file_id on `document_read_started`,
  `vision_fallback` gains `route=`, guard emits detected (INFO) + skipped (WARNING with
  `reason=`), events registered in `logging-events.md` (Task 8); `flow_run_id` context
  already bound by `intake_file`.
- [x] ERROR-SURFACING: PASS — no new silent path: guard skips WARN; escalation keeps the
  ≤1-page invariant for both orders (test-pinned); infra errors keep propagating to the
  MCP boundary / error topic; guard itself deliberately does NOT page (F4 precedent,
  owner-approved in design).
- [x] GROUND-TRUTH: PASS — External-API ledger filled; every volatile fact probed live
  this session (DDL ×2 rolled-back, EXPLAIN, 4-red pytest baseline, template-rebuild
  mechanics read from `tests/conftest.py:128-146`); nothing deferred to Execute.
- [x] CROSS-REFS: PASS — after final numbering, every `Task N` / `C-id` / `§4.x` pointer
  in this doc was re-grepped and points at the intended target (tasks 1–8, C1–C11).
- [x] RED-FIXTURES: PASS — non-exempt red claims proven: the 4-red baseline ran at Plan
  (`4 failed, 15 passed`); Task 1's post-flip red set derived from the live TEMP edit
  state; Task 7's red run is forced by the migration in the rebuilt template; remaining
  reds are new-module/new-kwarg (ImportError/TypeError — exempt class).
- [x] PATH-PIN: PASS — every cited path exists (ls/grep-verified this session) or is
  explicitly marked "Create:" in its task; the hand-off's nonexistent
  `docs/system/libs/intake.md` was corrected to `docs/system/apps/lab/intake.md` (C8).
- [x] BLAST-GREP: PASS — no DI-graph change (`DocumentReaderService` keeps its single
  provider; ctor kwargs are internal): construction sites enumerated by grep = 8 test
  sites + 1 provider; container resolution tests (`test_conduit_providers.py`,
  `test_libs_providers.py`) construct via the provider and need no edit.
