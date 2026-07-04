# Conveyor-1b — manager brain (plumbing) — Implementation Plan

> **For agentic workers:** implement task-by-task with TDD (`dev-execute`). Steps use checkbox
> (`- [ ]`) syntax. Subagents are FORBIDDEN for the WORK (project rule). English-only artifact.

**Goal:** Wire the manager's normalizer the same uniform `SurfaceConfig` way as `lab-operator`
(register surfaces `MANAGER_ANALYSES` + `TREATMENT`), author the shared `conductor.md` method, and
enum-type the 1a vision/file seams — **behaviour-neutral, no DB migration, no user-visible change**.

**Architecture:** A `build_normalizer_config(...)` builder replaces the two providers' inline literals;
the two Dishka keys (`NormalizerProcessManager` / `TreatmentNormalizerProcessManager`), the ≈20 flow
injections, and `NormalizerKillMiddleware` stay untouched — only *how the provider builds them* changes.
`SurfaceConfig` gains a `memory_namespace` field so the surface fully declares its Redis session
namespace. The new `LlmProvider`/`FileSource`/`FileCategory`/`LlmPurpose` StrEnums are threaded through
`FileRecord`, `FilesRepository.insert`, `LlmUsageRecorder.record`, and the vision read path so raw
strings no longer cross the port/model/recorder seams.

**Tech Stack:** Python 3.13 (StrEnum, PEP 695 type aliases), Dishka DI, asyncpg, Claude Agent SDK
(`RedisSessionStore`), structlog, pytest-asyncio + xdist.

## Global Constraints

- **Behaviour-neutral** — the live Potential pipeline (≈20 normalizer flow handlers) must behave
  byte-for-byte the same: same brain, same model (Opus), same memory (`"norm"`), same output. No
  existing *behaviour* test changes its assertion values.
- **No DB migration, no deploy** — `StrEnum` is a `str` subclass → zero DB churn. Big-bang rollout
  (foundation §17): build on `master`, do not push/deploy.
- **Opus lock stays greppable** — the builder uses the named `MODEL_OPUS` constant (never a bare
  `"opus"`), so the "all normalization on Opus" guarantee cannot silently regress.
- **Owner-governed files are READ-ONLY** — `.claude/rules/*`, `CLAUDE.md`, skills, hooks. This cycle
  edits ONLY `docs/development/**`, source, tests, `ai/common/rules/conductor.md`, and the four system
  specs listed in Task 7.
- **Plan asks the owner NOTHING** (owner rule 2026-07-03) — every fork is closed here.
- **Line length ≤ 88 cols**; `mypy --strict` clean (no `Any`, no bare generics); ruff families
  F E W I UP B C4 SIM RET PTH TC + ANN/S on touched files.
- **Fresh `/clear`'d Execute session**; commit each green task (pre-authorized) — green includes `mypy`.

---

## Context briefing

**Read FIRST (in full):**
- Design: `docs/development/plans/2026-07-03-conduit-1b-manager-brain-design.md` (the authority).
- Hand-off: `docs/development/handoff/conduit.md` (§ "Conveyor-1b — Design DONE", LOCKED + GOTCHAS).
- Foundation: `docs/development/plans/2026-07-02-conduit-0-foundation-design.md` §3/§4/§5/§9/§10.
- Rules: `.claude/rules/dependency-injection.md` §6/§15, `error-handling.md` §4/§6,
  `logging.md` (rules 1/2/4/10), `testing.md` (1/2/5/25), `templates.md` §14.

**Architecture facts pinned this session (verified in code, cited):**
- `SurfaceConfig` (frozen, slotted) lives in `libs/llm/engine/normalizer_surface.py`; `SURFACES` is a
  module-global `dict[Surface, SurfaceConfig]`; `register_surface` raises on a duplicate; the
  provider-side idempotent guard is `if cfg.surface not in SURFACES: register_surface(cfg)`
  (lab/vision pattern — `apps/lab/providers/intake.py:60`, `libs/providers/vision.py:61`).
- The injected `ClaudePool` from `ClaudePoolProvider.default_pool` **returns the module-global
  `DEFAULT_POOL`** (`libs/providers/claude_pools.py:33-35`) — the exact object the two managers already
  use via the `ClaudeProcessManager(pool: ClaudePool = DEFAULT_POOL)` default
  (`libs/llm/engine/claude_process_manager.py:127`). So injecting `ClaudePool` is byte-identical.
- `ClaudePoolProvider` is ALWAYS in the container (`libs/providers/__init__.py:23`, `get_libs_providers()`).
- `ClaudeProcessManager.__init__` default `max_turns=3` (`claude_process_manager.py:123`); the config
  carries no `max_turns` field, so constructing from it keeps the default → 3 preserved.
- `RedisSessionStore.__init__(self, r, *, surface: Surface)` where
  `type Surface = Literal["qa", "norm"]` (`libs/llm/engine/redis_session_store.py:32,42`). This is a
  DIFFERENT `Surface` from `libs.models.enums.Surface`.
- e2e/scenario tests never resolve the REAL normalizer providers: `E2ETestProvider` overrides
  `normalizer_pm`/`treatment_normalizer_pm` with `AsyncMock(spec=...)` and `_filter_providers` drops
  `NormalizerProvider`/`TreatmentNormalizerProvider` (`tests/mock_server/e2e_harness.py:55-64,131-136`).
  The four scenario tests read the manager from `e2e_bot.dispatcher["dishka_container"]` → mocks.
- The ONLY test that resolves the REAL normalizer providers from a minimal container is
  `tests/apps/potential/providers/test_normalizer_brain.py` (2 tests) — it must gain `ClaudePoolProvider()`.
- The ONLY production caller of `LlmUsageRecorder.record` is `libs/vision/gemini_reader.py:191` (the
  Claude fallback records NO usage). `apps/lab/mcp_tools.py:172` `service.record(...)` is
  `LabIntakeService.record` — a DIFFERENT method, unaffected.
- The ONLY external caller of `DocumentReaderService.read` is `libs/llm/mcp/tools/read_file.py:48`.
- `FileRecord(...)` is constructed in `libs/files/model.py:28` + 2 test files; `FilesRepository.insert`
  has ONE production caller (`libs/files/capture.py:73`).

**StrEnum ground truth (verified empirically this session — see Clarify log C5):**
`isinstance(Surface.LAB_OPERATOR, str) is True`; `Surface.LAB_OPERATOR == "lab_operator"`;
`str(...)`/`json.dumps(...)` both yield `"lab_operator"`; `.value` yields the string;
`FileCategory("unclassified")` coerces; `FileCategory("bogus")` raises `ValueError` (fail-loud).
→ Passing an enum where a string was passed is behaviour-neutral in BOTH console and JSON logs and at
the asyncpg `.value` param boundary. Because `StrEnum <: str`, an enum value is assignable to a `str`
param (so threading `Surface` INTO the still-`str` `record` is mypy-safe — see C8), but a plain `str` is
NOT assignable to a `Surface` param (so typing a `read(surface: Surface)` FORCES its test call sites to
pass enum members).

### Skill audit trail (§2)
- `python-idioms` — READ (StrEnum/`.value` idiom, guard clauses, import placement for the enum seam).
- `error-handling-patterns` — READ (no NEW error path added; the coercion-fail-loud choice §C4 follows
  the "fail fast on our own corrupt data" line; the narrow asyncpg swallow in `record` is unchanged).
- `structured-logging` — READ (no NEW log events; existing events preserved; enum renders as its value
  so `surface=`/`provider=` fields are byte-identical — OBSERVABILITY gate below).
- `python-testing-strategies` — READ (TDD per task; mock-at-boundary; existing behaviour tests unchanged).
- `python-layered-architecture` — SKIP-proof-noted: no new module/layer; a builder function is added to
  an existing engine module; providers stay in `apps/potential/providers/`.
- `python-design-patterns` — SKIP: no new abstraction/class hierarchy (a factory FUNCTION + enum
  members; the `SurfaceConfig` dataclass gains one field).
- `postgres-patterns` — SKIP: no SQL/schema/migration change (the INSERT column list + param order are
  unchanged; only Python-side values switch from `str` to `enum.value`, identical wire value).
- `redis-patterns` — SKIP: `RedisSessionStore` construction unchanged except the namespace is now read
  from `cfg.memory_namespace` (still `"norm"`).
- `async-python-patterns` — SKIP: no new task/TaskGroup/blocking/cancellation; provider `yield`/`stop_all`
  lifecycle unchanged.
- `fastapi-patterns` / `telegram-features` — SKIP: no api routes, no handlers/keyboards/FSM touched.
- `test-quality` / `python-performance` / `docker-*` — SKIP: thin plumbing; no hot path; no deploy config.
- `context7` — SKIP with proof: **no NEW external library/API surface** is introduced. Every touched lib
  (`enum.StrEnum` stdlib, `asyncpg` `.value` param — same as `manager_repo` `role.value`, Dishka
  `@provide` param injection — same as `LabIntakeProvider(operator_pool: LabOperatorPool)`, structlog
  field rendering) is used exactly as the codebase already uses it. The one volatile fact (StrEnum
  json/str rendering + PEP-695 alias import) was proven empirically (C5), not recalled.

**Out of scope:** splitting `call_bot.managers` / `lab_partners` (→ 1c); doctor/nurse tables (→ Conveyor-2);
attaching `conductor.md` to any brain (→ 1c); manager MCP tools; any UX/button change; any DB migration;
any deploy. Broader 1a-era doc-staleness beyond the four sync targets (see Task 7 note).

---

## Norms & Safeguards

- **Opus safety invariant** — `build_normalizer_config` MUST pin `model=MODEL_OPUS` (named constant).
  The re-pointed drift-lock (Task 2) greps for it; losing it = a silent regression to sonnet.
- **Idempotent registration** — every provider registers behind `if cfg.surface not in SURFACES`.
  `register_surface` itself raises on a duplicate (the loud guard for a genuine collision).
- **Fail-loud coercion** — `FileCategory(row[...])` / `FileSource(row[...])` MUST NOT have a silent
  fallback; a bad DB value should raise (our own controlled data — masking corruption is worse).
- **Memory namespace closed set** — `SurfaceConfig.memory_namespace` is typed to the SAME
  `Literal["qa","norm"]` as `RedisSessionStore`'s own `Surface` (imported aliased), so a typo can't
  split a manager's memory and mypy stays green when the value is passed to `RedisSessionStore(...)`.
- **Enum-at-the-boundary** — enums travel through Python signatures; `.value` is applied only at the
  asyncpg param call (matching `manager_repo`). Logs receive the enum (renders as its value).
- **No new log events, no new flow** — the `logging.md` flow drift-lock (`*_started`/`*_completed`) does
  not apply (1b adds no flow); existing events are preserved verbatim.

---

## Clarify log (every ambiguity → its resolution; NOTHING left open)

- **C1 — `memory_namespace` field TYPE.** Design §4.1/GOTCHA wrote `memory_namespace: str | None`.
  RESOLUTION: type it `MemoryNamespace | None` where
  `from libs.llm.engine.redis_session_store import Surface as MemoryNamespace` (the store's
  `Literal["qa","norm"]` alias). WHY: `RedisSessionStore.__init__` wants `Literal["qa","norm"]`; a
  `str | None` value (even narrowed to `str`) fails `mypy --strict` at
  `RedisSessionStore(r, surface=cfg.memory_namespace)` (a plain `str` is NOT assignable to the subtype).
  The aliased literal is the SAME closed set the store already enforces (single source; a new memory
  surface adds its literal to the store, and the field then accepts it). Verified importable + usable as
  an annotation (C5). Refines the design's `str | None` — a Plan-level typing choice (`dev-plan §5 TYPING`).
- **C2 — where `.value` is applied on `FilesRepository.insert`.** Design §4.3 typed only `source` on
  `insert` and pushed `category=FileCategory.UNCLASSIFIED.value` up into `capture.py` (asymmetric).
  RESOLUTION: type BOTH `insert(category: FileCategory, source: FileSource)` and apply `.value` INSIDE
  `insert` at the asyncpg params; `capture.py` passes enum members (`category=FileCategory.UNCLASSIFIED`,
  `source=source`). WHY: consistent "coerce at the DB boundary" (mirrors `file_record_from_row` coercing
  on READ); one place owns the `str↔enum` conversion. Behaviour-identical wire value either way.
- **C3 — `test_normalizer_brain.py` container.** The design named no test for it, but its two minimal
  containers (`make_async_container(NormalizerProvider(), context={Settings, redis.Redis})`) will FAIL
  to resolve once the provider gains a `claude_pool: ClaudePool` dependency. RESOLUTION: add
  `ClaudePoolProvider()` to both containers (it resolves standalone — `default_pool` has no deps).
- **C3b — EXECUTE DISCOVERY (Task 8 full suite): TWO MORE container tests need `ClaudePoolProvider()`.**
  `tests/apps/potential/providers/test_providers.py` and `test_other_service_provider.py` both build
  `make_async_container(_StubInfra(), *get_all_providers())`. `get_all_providers()` INCLUDES
  `NormalizerProvider`/`TreatmentNormalizerProvider`, and Dishka validates the WHOLE graph at
  container-BUILD time (not only on resolve), so adding the `claude_pool: ClaudePool` dep makes the
  build raise `GraphMissingFactoryError(ClaudePool)` — 11 errors — even though these tests never resolve
  the normalizer. `ClaudePoolProvider` lives in `get_libs_providers()` (NOT `get_all_providers()`), so
  the stub containers omit it. RESOLUTION: add `ClaudePoolProvider()` to both `container` fixtures (same
  standalone provider as C3). Behaviour-neutral test-infra fix; committed under Task 2's provider change.
- **C4 — coercion is fail-loud (no legacy-data risk).** The `files` table is NEW in 1a and NOT deployed
  → no legacy rows to be incompatible with (`database.md §19` backwards-read is about cross-deploy schema
  change; here neither schema nor deploy exists). 1a is the only writer, always `"unclassified"` + a
  valid `FileSource`. A bad value SHOULD raise. Forward-compat discipline: the later Gemini-Flash
  classifier that writes other `FileCategory` members must add the member to the enum BEFORE emitting it
  (add-member-first). Execute confirms `category`/`source` are `NOT NULL` in the 1a migration (Task 4).
- **C5 — StrEnum + PEP-695 rendering proven empirically** (not recalled): see the "StrEnum ground truth"
  block. Console + JSON logs and asyncpg `.value` are behaviour-neutral; the alias imports and yields
  `('qa','norm')`.
- **C6 — the two `-m vision` bank tests are ALREADY STALE from 1a** — DISCOVERY. Both
  `tests/apps/lab/test_vision_bank.py` and `tests/apps/lab/test_video_vision_bank.py` construct the OLD
  `DocumentReaderService(reader)` (single positional arg; real ctor is `(*, primary, fallback,
  files_repo)`) and call `service.read(telegram_id=..., prompt=...)` with NO `file_id`/`surface`. They
  are hidden from the green suite by `@pytest.mark.vision` (`-m 'not vision'`) + a skip-when-unconfigured
  guard, so they never run and never went red. The design's GOTCHA to "update hard-coded `surface=` to
  the enum" is a NO-OP there — there is no `surface=` to update, and the staleness is deeper (1a ctor).
  RESOLUTION: 1b does NOT touch them (out of scope; fixing needs real FileRef/file_id fixtures). Logged
  as an owner-proposal (Task 8 hand-off) for the LAB acceptance/cleanup pass.
- **C7 — `test_read_file_tool.py` is TIGHTENED (Task 5 anchor); `test_conduit_providers.py` unchanged.**
  `test_read_file_tool.py`'s forward assertion is tightened from `== "lab_operator"` to
  `is Surface.LAB_OPERATOR` — the Task 5 red-green (RED while `read_file` passes `ctx.surface.value`,
  GREEN once it forwards `ctx.surface or Surface.DOCUMENT_READER`). `test_conduit_providers.py` needs NO
  change: it only resolves providers (isinstance) — no `.record` call — and `VisionProvider` is unchanged;
  Execute confirms it green (Task 5 Step verification is folded into the full suite, Task 8).
- **C8 — task ORDER: thread `Surface` (Task 5) BEFORE typing `record` (Task 6).** Typing `record` first
  would leave its sole caller `gemini_reader._record_usage` mypy-red (it still passes a `str` `surface`)
  until the threading task — so that commit would not be individually green (green includes mypy). Because
  `StrEnum <: str`, threading `Surface` first is mypy-green even while `record` still declares
  `surface: str` (an enum is assignable to a `str` param). Then typing `record` is a clean follow-up
  where the caller already passes a `Surface`. Each commit is fully green. (Type-tightening tasks lack a
  natural pytest red-green because `StrEnum <: str`; each is given a genuine `is <member>` anchor —
  Task 4 a coercion test, Task 5 the `read_file` forward assertion, Task 6 a recorder-arg test.)

---

## Task graph (order by dependency; `[P]` = independent)

- **Task 1** — `SurfaceConfig.memory_namespace` + `build_normalizer_config` (+ builder tests).
- **Task 2** — rewrite the two normalizer providers onto the builder; re-point the Opus drift-lock; fix
  `test_normalizer_brain.py` container. *(depends on Task 1)*
- **Task 3 `[P]`** — author `ai/common/rules/conductor.md` (new; not attached).
- **Task 4 `[P]`** — enum-type `FileRecord` / `file_record_from_row` / `FilesRepository.insert` /
  `capture.py` (+ coercion test, `test_capture.py`, `test_files_repo.py`).
- **Task 5 `[P]`** — thread `Surface` through the vision read path (gemini/claude/document_reader/read_file);
  `record` still declares `surface: str` (enum is assignable) (+ reader/service tests; verify
  `test_read_file_tool.py` green).
- **Task 6** — `LlmPurpose` + enum-type `LlmUsageRecorder.record`; update `_record_usage` to pass enum
  members (+ `test_usage.py`, tighten the gemini recorder-arg assertion). *(depends on Task 5)*
- **Task 7 `[P]`** — knowledge-sync the four system specs.
- **Task 8** — full-suite + `/lint` (ruff + mypy + PyCharm-if-available) + carry proposal #7; hand-off.

---

## Task 1 — `SurfaceConfig.memory_namespace` + `build_normalizer_config`

**Files:**
- Modify: `libs/llm/engine/normalizer_surface.py`
- Test: `tests/libs/llm/engine/test_normalizer_surface.py`

**Interfaces:**
- Produces: `build_normalizer_config(*, surface: Surface, brain_dir: str, claude_pool: ClaudePool)
  -> SurfaceConfig`; `SurfaceConfig.memory_namespace: MemoryNamespace | None = None`
  (`MemoryNamespace = Literal["qa","norm"]`).
- Consumes: `MODEL_OPUS`, `DENY_ALL_FS`, `ClaudePool`, `Surface`, `RedisSessionStore.Surface` alias.

- [ ] **Step 1: Write the failing tests** — append to `tests/libs/llm/engine/test_normalizer_surface.py`:

```python
def test_build_normalizer_config_shape_manager() -> None:
    from libs.llm.engine.claude_process_manager import DENY_ALL_FS, MODEL_OPUS
    from libs.llm.engine.normalizer_surface import build_normalizer_config

    pool = ClaudePool("default", asyncio.Semaphore(2))
    cfg = build_normalizer_config(
        surface=Surface.MANAGER_ANALYSES, brain_dir="/srv/norm", claude_pool=pool
    )
    assert cfg.surface is Surface.MANAGER_ANALYSES
    assert cfg.brain_dir == "/srv/norm"
    assert cfg.pool is pool
    assert cfg.memory is True
    assert cfg.memory_namespace == "norm"
    assert cfg.model == MODEL_OPUS
    assert cfg.tools == ""
    assert cfg.output_language is None
    assert cfg.disallowed_tools == DENY_ALL_FS


def test_build_normalizer_config_treatment_shares_norm_namespace() -> None:
    from libs.llm.engine.normalizer_surface import build_normalizer_config

    pool = ClaudePool("default", asyncio.Semaphore(2))
    cfg = build_normalizer_config(
        surface=Surface.TREATMENT, brain_dir="/srv/norm", claude_pool=pool
    )
    assert cfg.surface is Surface.TREATMENT
    assert cfg.memory_namespace == "norm"  # one memory per manager-person


def test_existing_configs_default_memory_namespace_to_none() -> None:
    lab = ClaudePool("lab", asyncio.Semaphore(2))
    cfg = build_document_reader_config(brain_dir="/d", lab_pool=lab)
    assert cfg.memory_namespace is None  # memory-less surfaces keep the default
```

- [ ] **Step 2: Run — expect FAIL**

Run: `pytest tests/libs/llm/engine/test_normalizer_surface.py -q`
Expected: FAIL — `ImportError: cannot import name 'build_normalizer_config'` (and a `memory_namespace`
attribute error on the third test).

- [ ] **Step 3: Add the field + builder** in `libs/llm/engine/normalizer_surface.py`.

Extend the imports:

```python
from libs.llm.engine.claude_process_manager import (
    DENY_ALL_FS,
    DENY_WRITE_EXEC,
    MODEL_OPUS,
    ClaudeModel,
)
from libs.llm.engine.redis_session_store import Surface as MemoryNamespace
```

Add the field at the END of `SurfaceConfig` (defaults group — keeps positional compat):

```python
    disallowed_tools: tuple[str, ...] = ()
    # The RedisSessionStore namespace when memory=True (config-declares the
    # surface's memory group). None for memory-less surfaces. Same closed set as
    # the store's own `Surface` literal, so a typo can't split a manager's memory.
    memory_namespace: MemoryNamespace | None = None
```

Add the builder (next to `build_lab_operator_config`):

```python
def build_normalizer_config(
    *, surface: Surface, brain_dir: str, claude_pool: ClaudePool
) -> SurfaceConfig:
    """The manager's normalizer surface (foundation §4/§5). Opus text reasoning;
    per-UI-language output; no SDK built-ins (tool-less in 1b); MEMORY on — one
    Redis session per manager-person, namespace "norm". Used for BOTH
    MANAGER_ANALYSES (regular) and TREATMENT — identical wiring today; the two are
    distinct surfaces so 1c can gate their tools apart."""
    return SurfaceConfig(
        surface=surface,
        brain_dir=brain_dir,
        output_language=None,      # per UI lang (normalizer flips ru/uz)
        tools="",                  # no SDK built-ins
        pool=claude_pool,          # == DEFAULT_POOL (behaviour preserved)
        memory=True,
        memory_namespace="norm",   # one memory per manager-person
        model=MODEL_OPUS,          # named constant → the Opus lock stays greppable
        disallowed_tools=DENY_ALL_FS,
    )
```

- [ ] **Step 4: Run — expect PASS** (new + pre-existing surface tests)

Run: `pytest tests/libs/llm/engine/test_normalizer_surface.py -q`
Expected: PASS (all — the new field defaults to `None` for `build_document_reader_config` /
`build_lab_operator_config`).

- [ ] **Step 5: Commit**

```bash
git add libs/llm/engine/normalizer_surface.py tests/libs/llm/engine/test_normalizer_surface.py
git commit -m "feat(conduit-1b): SurfaceConfig.memory_namespace + build_normalizer_config builder"
```

**Definition of Done:** `build_normalizer_config(surface=MANAGER_ANALYSES|TREATMENT, ...)` returns a
config with `memory=True`, `memory_namespace="norm"`, `model=MODEL_OPUS`, `tools=""`,
`disallowed_tools=DENY_ALL_FS`, `output_language=None`, `pool` == the injected pool; existing configs
report `memory_namespace is None`. **Risk/rollback:** pure addition; revert the commit.

---

## Task 2 — rewrite the normalizer providers onto the builder

**Files:**
- Modify: `apps/potential/providers/normalizer.py`
- Test: `tests/apps/potential/providers/test_normalizer_provider.py` (re-point drift-lock),
  `tests/apps/potential/providers/test_normalizer_brain.py` (add `ClaudePoolProvider()`)

**Interfaces:**
- Consumes: `build_normalizer_config`, `SURFACES`, `register_surface`, `Surface`, `ClaudePool`,
  `RedisSessionStore` (via the config).
- Produces: the two Dishka keys `NormalizerProcessManager` / `TreatmentNormalizerProcessManager`
  (UNCHANGED types), now built from `SurfaceConfig`.

- [ ] **Step 1: Re-point the Opus drift-lock (failing test first)** — replace
  `test_both_providers_wire_opus` in `tests/apps/potential/providers/test_normalizer_provider.py`:

```python
def test_both_providers_wire_opus() -> None:
    # All normalization runs on Opus 4.8 (design §2.7). After the SurfaceConfig
    # unification the Opus choice lives in build_normalizer_config; assert (a) the
    # builder pins model=MODEL_OPUS and (b) BOTH providers construct via it under
    # the two conduit surfaces — so "all normalization on Opus" cannot silently
    # regress and both surfaces are registered.
    builder_src = Path("libs/llm/engine/normalizer_surface.py").read_text()
    assert "def build_normalizer_config(" in builder_src
    assert "model=MODEL_OPUS" in builder_src

    prov_src = Path("apps/potential/providers/normalizer.py").read_text()
    assert prov_src.count("build_normalizer_config(") == 2
    assert "class NormalizerProvider" in prov_src
    assert "class TreatmentNormalizerProvider" in prov_src
    assert "Surface.MANAGER_ANALYSES" in prov_src
    assert "Surface.TREATMENT" in prov_src
```

- [ ] **Step 2: Run — expect FAIL**

Run: `pytest tests/apps/potential/providers/test_normalizer_provider.py::test_both_providers_wire_opus -q`
Expected: FAIL — `normalizer.py` does not yet contain `build_normalizer_config(` (count 0 ≠ 2).

- [ ] **Step 3: Rewrite `apps/potential/providers/normalizer.py`** — keep the two subclasses verbatim
  (their docstrings + `__slots__`); replace only the two `Provider` bodies + the imports. **The two
  providers are DISTINCT — do NOT copy one for the other:** `NormalizerProvider` →
  `surface=Surface.MANAGER_ANALYSES` + constructs `NormalizerProcessManager`; `TreatmentNormalizerProvider`
  → `surface=Surface.TREATMENT` + constructs `TreatmentNormalizerProcessManager`. Both are written out in
  full below.

```python
from __future__ import annotations

from collections.abc import AsyncIterator

import redis.asyncio as redis
from dishka import Provider, Scope, provide

from libs.core.config import Settings
from libs.llm.engine.claude_pool import ClaudePool
from libs.llm.engine.claude_process_manager import ClaudeProcessManager
from libs.llm.engine.normalizer_surface import (
    SURFACES,
    build_normalizer_config,
    register_surface,
)
from libs.llm.engine.redis_session_store import RedisSessionStore
from libs.models.enums import Surface


class NormalizerProcessManager(ClaudeProcessManager):
    """Regular normalizer — every flow except the two treatment flows. Wired on
    Opus 4.8 by NormalizerProvider (2026-06-09 claude-cli-rework design §2.7:
    all normalization on Opus)."""

    __slots__ = ()


class TreatmentNormalizerProcessManager(ClaudeProcessManager):
    """Treatment normalizer — verdict_treatment + treatment_prolong only.

    Identical wiring to NormalizerProcessManager (same cwd / rules / prompt /
    Opus model since the 2026-06-09 design §2.7 moved everything to Opus). The
    class exists as
    a separate Dishka DI key so the treatment flows resolve their own APP-scope
    manager and NormalizerKillMiddleware can enumerate both manager types.
    """

    __slots__ = ()


class NormalizerProvider(Provider):
    scope = Scope.APP

    @provide
    async def normalizer_process_manager(
        self, settings: Settings, r: redis.Redis, claude_pool: ClaudePool
    ) -> AsyncIterator[NormalizerProcessManager]:
        # Unified onto SurfaceConfig (conduit-1b): the manager brain now lives in
        # the SURFACES registry like lab-operator. Behaviour-identical — the
        # builder reproduces every arg (Opus, DENY_ALL_FS, tools="", "norm"
        # memory, pool == DEFAULT_POOL, max_turns=3 default).
        cfg = build_normalizer_config(
            surface=Surface.MANAGER_ANALYSES,
            brain_dir=settings.potential_normalizer_project_path,
            claude_pool=claude_pool,
        )
        if cfg.surface not in SURFACES:
            register_surface(cfg)
        assert cfg.memory_namespace is not None  # normalizer surface always has memory
        mgr = NormalizerProcessManager(
            cwd=cfg.brain_dir,
            brain_dir=cfg.brain_dir,
            disallowed_tools=cfg.disallowed_tools,
            tools=cfg.tools,
            model=cfg.model,
            pool=cfg.pool,
            session_store=RedisSessionStore(r, surface=cfg.memory_namespace),
        )
        yield mgr
        await mgr.stop_all()


class TreatmentNormalizerProvider(Provider):
    scope = Scope.APP

    @provide
    async def treatment_normalizer_process_manager(
        self, settings: Settings, r: redis.Redis, claude_pool: ClaudePool
    ) -> AsyncIterator[TreatmentNormalizerProcessManager]:
        cfg = build_normalizer_config(
            surface=Surface.TREATMENT,
            brain_dir=settings.potential_normalizer_project_path,
            claude_pool=claude_pool,
        )
        if cfg.surface not in SURFACES:
            register_surface(cfg)
        assert cfg.memory_namespace is not None  # normalizer surface always has memory
        mgr = TreatmentNormalizerProcessManager(
            cwd=cfg.brain_dir,
            brain_dir=cfg.brain_dir,
            disallowed_tools=cfg.disallowed_tools,
            tools=cfg.tools,
            model=cfg.model,
            pool=cfg.pool,
            session_store=RedisSessionStore(r, surface=cfg.memory_namespace),
        )
        yield mgr
        await mgr.stop_all()
```

- [ ] **Step 4: Fix `test_normalizer_brain.py`** — add `ClaudePoolProvider()` to BOTH containers so the
  new `claude_pool` dep resolves; assert the surface got registered. Add the import and edit the two
  `make_async_container` calls:

```python
from libs.providers.claude_pools import ClaudePoolProvider
```

In `test_normalizer_provider_injects_brain_and_deny_list`:

```python
    container = make_async_container(
        ClaudePoolProvider(),
        NormalizerProvider(),
        context={Settings: settings, redis.Redis: MagicMock(spec=redis.Redis)},
    )
    mgr = await container.get(NormalizerProcessManager)
    assert mgr._system_prompt is not None  # brain injected, not legacy
    assert mgr._disallowed == DENY_ALL_FS
    from libs.llm.engine.normalizer_surface import SURFACES
    from libs.models.enums import Surface

    assert Surface.MANAGER_ANALYSES in SURFACES  # unification: registered on resolve
    await container.close()
```

In `test_treatment_normalizer_provider_injects_brain_and_deny_list`:

```python
    container = make_async_container(
        ClaudePoolProvider(),
        TreatmentNormalizerProvider(),
        context={Settings: settings, redis.Redis: MagicMock(spec=redis.Redis)},
    )
    mgr = await container.get(TreatmentNormalizerProcessManager)
    assert mgr._system_prompt is not None
    assert mgr._disallowed == DENY_ALL_FS
    from libs.llm.engine.normalizer_surface import SURFACES
    from libs.models.enums import Surface

    assert Surface.TREATMENT in SURFACES
    await container.close()
```

- [ ] **Step 5: Run — expect PASS** (provider + drift-lock + brain tests)

Run:
```bash
pytest tests/apps/potential/providers/test_normalizer_provider.py \
       tests/apps/potential/providers/test_normalizer_brain.py -q
```
Expected: PASS. (`test_treatment_manager_is_subclass_on_opus`, `test_bare_normalizer_class_default_is_sonnet`,
`test_regular_normalizer_can_run_opus` still pass — the subclasses/base-default are untouched.)

- [ ] **Step 6: Run the two UNAFFECTED normalizer drift-locks — expect PASS unchanged** (they grep flow
  files / `text_input_cli.py` / `normalizer_kill.py` / handlers `__init__.py` / `claude_banners.py`,
  none touched):

Run:
```bash
pytest tests/apps/potential/flows/test_normalizer_lifecycle_driftlock.py \
  tests/apps/potential/features/potential_pipeline/handlers/track_b/test_treatment_opus_injection_driftlock.py -q
```
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add apps/potential/providers/normalizer.py \
  tests/apps/potential/providers/test_normalizer_provider.py \
  tests/apps/potential/providers/test_normalizer_brain.py
git commit -m "refactor(conduit-1b): build normalizers from SurfaceConfig; register MANAGER_ANALYSES/TREATMENT"
```

**Definition of Done:** both providers construct via `build_normalizer_config` under
`Surface.MANAGER_ANALYSES` / `Surface.TREATMENT`; resolving each registers its surface (idempotent);
the two Dishka keys/types are unchanged so the ≈20 flow injections + kill-middleware are untouched;
Opus + `"norm"` memory preserved. **Risk/rollback:** revert the commit — the subclasses are unchanged
so flows keep resolving.

---

## Task 3 `[P]` — author `ai/common/rules/conductor.md`

**Files:**
- Create: `ai/common/rules/conductor.md`

- [ ] **Step 1: Write the file** verbatim from the owner-approved design §4.2 draft:

```markdown
# Conductor — how an operator reasons

You are a conductor, not a button translator. Nobody tells you the next action — you work it
out. Your inputs arrive in labelled blocks that are for REASONING ONLY, never echoed back:
ROLE (who handed this to you), HISTORY (this girl's current cycle), STATE (her card now),
INPUT (what just arrived). Every time, in this order:

1. **See the target set.** From STATE and your surface's rules, work out what the COMPLETE set
   SHOULD be for this girl at this point — her program, her stage. Reason it out; there is no
   fixed script.
2. **Compare with history.** Hold that target against HISTORY and STATE: what is already done,
   what is still missing, and — above all — what CONTRADICTS the chronology.
3. **Act or ask — one thing.** If you can act, act through your own tools. If something is
   missing or unclear, ask ONE focused question — the single most important gap — and name the
   exact HISTORY fact behind it. Never an interrogation.
4. **When unsure, ask; never invent.** You know only what your rules and these blocks say.
   Ambiguous input, or input that contradicts HISTORY → ask. Never guess a "reasonable"
   reading, never add a fact that is not there.
5. **Let the person see and undo — confirm what is ambiguous or irreversible.** Never commit
   something the person cannot see and correct. Present anything ambiguous, or anything that
   leaves your surface, for confirmation first; where your surface treats an input as
   unambiguous (a recognized form), commit it and acknowledge visibly instead of asking.
   Correcting and cancelling stay open. You advise; the person decides.
6. **Never let the person get stuck.** If a hard rule blocks what they ask, do not just refuse.
   Question them closely on WHY, then let it through ONLY when your tool records the
   justification (an event with its flag) — code keeps the invariant, you judge the reason.

Your surface supplies the concrete target set, the tools that are your hands, and the language.
This file is only the method.
```

- [ ] **Step 2: Verify the structure drift-lock stays green** (it uses `is_file()` for
  `ai/common/rules/`, not an exact-set — adding a file is safe):

Run: `pytest tests/libs/docs/test_docs_system_structure.py -q`
Expected: PASS.

- [ ] **Step 3: Commit**

```bash
git add ai/common/rules/conductor.md
git commit -m "docs(conduit-1b): author shared conductor.md method (not attached until 1c)"
```

**Definition of Done:** `ai/common/rules/conductor.md` exists with the approved method text; NOT
referenced by any `SurfaceConfig.common` in 1b. **Risk/rollback:** delete the file.

---

## Task 4 `[P]` — enum-type `FileRecord` / `insert` / `capture`

**Files:**
- Modify: `libs/files/model.py`, `libs/files/repo.py`, `libs/files/capture.py`
- Test: `tests/libs/files/test_files_repo.py` (coercion test + enum members),
  `tests/libs/files/test_capture.py` (enum members)

**Interfaces:**
- Produces: `FileRecord.category: FileCategory`, `FileRecord.source: FileSource`;
  `file_record_from_row` coerces both; `FilesRepository.insert(*, category: FileCategory, ...,
  source: FileSource, ...)` (applies `.value` at the asyncpg params).
- Consumes: `FileCategory`, `FileSource` (existing enums).

- [ ] **Step 1: Write the coercion test + switch existing calls to enum members (failing first).**

Add to `tests/libs/files/test_files_repo.py` (import + a new real-PG coercion test) and switch the FIVE
existing `repo.insert(...)` calls from `category="unclassified"` / `source="lab"` to enum members:

```python
from libs.models.enums import FileCategory, FileSource
```

```python
async def test_insert_and_read_coerce_enum_fields(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    # file_record_from_row must COERCE the raw text columns back to enum members
    # (the read-side validation gate) — not leave them as plain strings.
    repo = FilesRepository(test_pool)
    rec = await repo.insert(
        contact_id=None,
        category=FileCategory.UNCLASSIFIED,
        telegram_file_id="C",
        content_hash="h",
        mime=None,
        size_bytes=1,
        source=FileSource.LAB,
        created_by=1,
    )
    assert rec.category is FileCategory.UNCLASSIFIED
    assert rec.source is FileSource.LAB
    got = await repo.by_telegram_file_id("C")
    assert got is not None
    assert got.category is FileCategory.UNCLASSIFIED
    assert got.source is FileSource.LAB
```

In `tests/libs/files/test_capture.py` — add `FileCategory` to the enum import and switch the `_record()`
helper base to enum members (`category=FileCategory.UNCLASSIFIED`, `source=FileSource.LAB`):

```python
from libs.models.enums import FileCategory, FileSource
```

- [ ] **Step 2: Run — expect FAIL** (the coercion test)

Run: `pytest tests/libs/files/test_files_repo.py::test_insert_and_read_coerce_enum_fields -q`
Expected: FAIL — `file_record_from_row` still returns `category="unclassified"` (a plain `str`), so
`rec.category is FileCategory.UNCLASSIFIED` is False (a plain str is not the enum member).

- [ ] **Step 3: `libs/files/model.py`** — runtime-import the enums (needed for coercion) + retype +
  coerce:

```python
from libs.models.enums import FileCategory, FileSource
```

```python
@dataclass(frozen=True, slots=True)
class FileRecord:
    id: int
    contact_id: int | None
    category: FileCategory
    telegram_file_id: str | None
    gs_uri: str | None
    content_hash: str
    mime: str | None
    size_bytes: int | None
    source: FileSource
    created_by: int | None


def file_record_from_row(row: asyncpg.Record) -> FileRecord:
    return FileRecord(
        id=row["id"],
        contact_id=row["contact_id"],
        category=FileCategory(row["category"]),
        telegram_file_id=row["telegram_file_id"],
        gs_uri=row["gs_uri"],
        content_hash=row["content_hash"],
        mime=row["mime"],
        size_bytes=row["size_bytes"],
        source=FileSource(row["source"]),
        created_by=row["created_by"],
    )
```

- [ ] **Step 4: `libs/files/repo.py`** — import the enums, retype the `insert` params, `.value` at the
  asyncpg call:

```python
from libs.files.model import FileRecord, file_record_from_row
from libs.models.enums import FileCategory, FileSource
```

```python
    async def insert(
        self,
        *,
        contact_id: int | None,
        category: FileCategory,
        telegram_file_id: str | None,
        content_hash: str,
        mime: str | None,
        size_bytes: int | None,
        source: FileSource,
        created_by: int | None,
        gs_uri: str | None = None,
    ) -> FileRecord:
        row = await self._pool.fetchrow(
            """
            INSERT INTO call_bot.files
                (contact_id, category, telegram_file_id, gs_uri, content_hash,
                 mime, size_bytes, source, created_by)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
            RETURNING *
            """,
            contact_id,
            category.value,
            telegram_file_id,
            gs_uri,
            content_hash,
            mime,
            size_bytes,
            source.value,
            created_by,
        )
        assert row is not None  # INSERT ... RETURNING always yields a row
        record = file_record_from_row(row)
        logger.info(
            "file_row_inserted",
            file_id=record.id,
            contact_id=contact_id,
            source=source,
            telegram_file_id=telegram_file_id,
        )
        return record
```

Then `libs/files/capture.py` — move the enum import to runtime (it uses `FileCategory.UNCLASSIFIED` at
runtime) and pass enum members to `insert`:

```python
from libs.models.enums import FileCategory, FileSource
```
(remove `FileSource` from the `TYPE_CHECKING` block)

```python
        record = await self._repo.insert(
            contact_id=contact_id,
            category=FileCategory.UNCLASSIFIED,
            telegram_file_id=file_id,
            content_hash=content_hash,
            mime=mime,
            size_bytes=size,
            source=source,
            created_by=created_by,
        )
```
(The two `logger.*(..., source=source.value)` lines stay — `source` is a `FileSource`.)

- [ ] **Step 5: Run — expect PASS + mypy clean**

Run:
```bash
pytest tests/libs/files/test_capture.py tests/libs/files/test_files_repo.py -q
uv run mypy libs/files/model.py libs/files/repo.py libs/files/capture.py
```
Expected: PASS + no mypy errors.

- [ ] **Step 6: Confirm `category`/`source` are `NOT NULL` in the 1a migration** (C4 fail-loud safety):

Run: `grep -rniE "category|source|create table" db/migrations/conduit/*.sql | grep -i "files\|not null\|category\|source"`
Expected: the `files` table's `category` and `source` columns are `NOT NULL` (so `FileCategory(None)` is
unreachable). If NOT — STOP and note it in the hand-off (the coercion would need a None-guard); do NOT
invent a migration in 1b.

- [ ] **Step 7: Commit**

```bash
git add libs/files/model.py libs/files/repo.py libs/files/capture.py \
  tests/libs/files/test_capture.py tests/libs/files/test_files_repo.py
git commit -m "refactor(conduit-1b): enum-type FileRecord/FilesRepository.insert/capture (coerce at DB boundary)"
```

**Definition of Done:** `FileRecord.category`/`.source` are enums; `file_record_from_row` coerces (bad
value fails loud); `insert` takes enums and writes `.value`; `capture` passes enum members; DB rows are
byte-identical. **Risk/rollback:** revert; no schema change to undo.

---

## Task 5 `[P]` — thread `Surface` through the vision read path

**Files:**
- Modify: `libs/vision/gemini_reader.py`, `libs/vision/claude_reader.py`,
  `libs/llm/engine/document_reader.py`, `libs/llm/mcp/tools/read_file.py`
- Test: `tests/libs/vision/test_gemini_reader.py`, `tests/libs/vision/test_claude_reader.py`,
  `tests/libs/llm/engine/test_document_reader.py`; verify `tests/libs/llm/mcp/test_read_file_tool.py` green.

**Interfaces:**
- `DocumentReaderService.read(*, telegram_id: int, prompt: str, file_id: str | None, surface: Surface)`;
  `GeminiVisionReader.read(*, ..., surface: Surface)` + `_record_usage(*, ..., surface: Surface)`;
  `ClaudeVisionReader.read(*, ..., surface: Surface)`.
- Consumes: `Surface`. `record` still declares `surface: str` in this task — a `Surface` is assignable
  to it (`StrEnum <: str`), so this task is mypy-green without touching `record` (that is Task 6).

- [ ] **Step 1: Update the reader/service tests (mypy-forced first)** — a plain `str` is NOT assignable
  to a `Surface` param, so switching `surface: str` → `Surface` requires the test call sites to pass enum
  members.

`tests/libs/vision/test_gemini_reader.py` — add `from libs.models.enums import Surface`; change every
`surface="lab_operator"` in the seven `reader.read(...)` calls to `surface=Surface.LAB_OPERATOR`. Leave
the recorder-arg assertions (`kw["provider"] == "gemini"`, `kw["surface"] == "lab_operator"`) unchanged —
`_record_usage` still passes `provider=LlmProvider.GEMINI.value` and `surface=<Surface>` here (both equal
the strings). Task 6 tightens them.

`tests/libs/vision/test_claude_reader.py` — add `from libs.models.enums import Surface`; change every
`surface="lab_operator"` (six sites) to `surface=Surface.LAB_OPERATOR`.

`tests/libs/llm/engine/test_document_reader.py` — add
`from libs.models.enums import FileCategory, FileSource, Surface`; retype `_BASE_RECORD` to
`category=FileCategory.UNCLASSIFIED` / `source=FileSource.LAB`; change every `surface="lab_operator"`
(five `svc.read(...)` sites) to `surface=Surface.LAB_OPERATOR`.

`tests/libs/llm/mcp/test_read_file_tool.py` — the RED-GREEN ANCHOR for this task. `Surface` is already
imported. Tighten the forward assertion so it pins that the tool forwards the real ENUM (not a
re-derived string):

```python
    assert svc.read.call_args.kwargs["file_id"] == "F1"
    assert svc.read.call_args.kwargs["surface"] is Surface.LAB_OPERATOR
```

- [ ] **Step 2: Run — expect FAIL** (the read_file_tool anchor):

Run: `pytest tests/libs/llm/mcp/test_read_file_tool.py::test_read_file_run_resolves_service_from_container -q`
Expected: FAIL — `read_file.py` still passes `ctx.surface.value` (the string `"lab_operator"`), so
`kwargs["surface"] is Surface.LAB_OPERATOR` is False (a fresh `str`, not the enum singleton).

- [ ] **Step 3: `libs/vision/gemini_reader.py`** — retype `read`/`_record_usage` `surface` param to
  `Surface`. Import it:

```python
from libs.models.enums import LlmProvider, Surface
```

Change `async def read(self, *, ref, prompt, telegram_id, contact_id, surface: str)` →
`surface: Surface`; and `_record_usage(self, resp, *, contact_id, surface: str)` → `surface: Surface`.
The `record(...)` call and the `logger.*(..., provider=LlmProvider.GEMINI.value, ...)` lines are
UNCHANGED here (Task 6 switches `record` to enum members). `surface=surface` log fields now render the
enum's value (identical).

- [ ] **Step 4: `libs/vision/claude_reader.py`** — `from libs.models.enums import LlmProvider, Surface`;
  change `read(..., surface: str)` → `surface: Surface`. (No `record` call here; the `logger.*(surface=)`
  fields render identically.)

- [ ] **Step 5: `libs/llm/engine/document_reader.py`** — add `Surface` under the existing
  `if TYPE_CHECKING:` block:

```python
if TYPE_CHECKING:
    from libs.files.repo import FilesRepository
    from libs.models.enums import Surface
    from libs.vision.reader import VisionReader
```

Change `async def read(self, *, telegram_id: int, prompt: str, file_id: str | None, surface: str)` →
`surface: Surface`. (It forwards `surface=surface` to `_primary.read` / `_fallback.read` and logs it —
no other change.)

- [ ] **Step 6: `libs/llm/mcp/tools/read_file.py`** — pass the enum (drop the `.value` / string
  fallback). `Surface` is already imported:

```python
    facts = await service.read(
        telegram_id=ctx.telegram_id,
        prompt=str(args.get("prompt", "")),
        file_id=ctx.file_id,
        surface=ctx.surface or Surface.DOCUMENT_READER,
    )
```

- [ ] **Step 7: Run — expect PASS** (readers + service + tool + mypy)

Run:
```bash
pytest tests/libs/vision/test_gemini_reader.py tests/libs/vision/test_claude_reader.py \
  tests/libs/llm/engine/test_document_reader.py tests/libs/llm/mcp/test_read_file_tool.py -q
uv run mypy libs/vision/gemini_reader.py libs/vision/claude_reader.py \
  libs/llm/engine/document_reader.py libs/llm/mcp/tools/read_file.py
```
Expected: PASS + no mypy errors. `test_read_file_tool.py` now passes with the tightened
`kwargs["surface"] is Surface.LAB_OPERATOR` assertion.

- [ ] **Step 8: Commit**

```bash
git add libs/vision/gemini_reader.py libs/vision/claude_reader.py \
  libs/llm/engine/document_reader.py libs/llm/mcp/tools/read_file.py \
  tests/libs/vision/test_gemini_reader.py tests/libs/vision/test_claude_reader.py \
  tests/libs/llm/engine/test_document_reader.py tests/libs/llm/mcp/test_read_file_tool.py
git commit -m "refactor(conduit-1b): thread Surface enum through the vision read path"
```

**Definition of Done:** `surface` is a `Surface` from `read_file` → `document_reader.read` →
gemini/claude `read` → `_record_usage`; logs render identically; `record` still accepts it (`Surface <:
str`). **Risk/rollback:** revert the commit.

---

## Task 6 — `LlmPurpose` + enum-type `LlmUsageRecorder.record`

**Files:**
- Modify: `libs/models/enums.py`, `libs/llm/usage.py`, `libs/vision/gemini_reader.py` (`_record_usage`)
- Test: `tests/libs/llm/test_usage.py`, `tests/libs/vision/test_gemini_reader.py` (tighten the
  recorder-arg assertion)

**Interfaces:**
- Produces: `LlmPurpose(StrEnum)` with `VISION = "vision"`; `record(*, provider: LlmProvider,
  surface: Surface, contact_id: int | None, tokens_in: int, tokens_out: int, cost_usd: float,
  purpose: LlmPurpose) -> None`.
- Consumes: `Surface` already threaded into `_record_usage` (Task 5). Depends on Task 5.

- [ ] **Step 1: Tighten the recorder-arg assertion + switch test_usage to enums (failing first).**

In `tests/libs/vision/test_gemini_reader.py::test_gemini_read_parses_and_records_usage`, tighten the
provider assertion and add a purpose assertion (add `LlmPurpose`, `LlmProvider` to imports):

```python
from libs.models.enums import LlmProvider, LlmPurpose, Surface
```

```python
    assert kw["provider"] is LlmProvider.GEMINI
    assert kw["purpose"] is LlmPurpose.VISION
    assert kw["surface"] is Surface.LAB_OPERATOR
```

In `tests/libs/llm/test_usage.py`, add the import and switch both `rec.record(...)` calls to enum members:

```python
from libs.llm.usage import LlmUsageRecorder
from libs.models.enums import LlmProvider, LlmPurpose, Surface
```
`test_record_writes_row`: `provider=LlmProvider.GEMINI, surface=Surface.LAB_OPERATOR,
purpose=LlmPurpose.VISION` (contact/token args unchanged). `test_record_swallows_db_error`:
`provider=LlmProvider.GEMINI, surface=Surface.LAB_OPERATOR, purpose=LlmPurpose.VISION`. The DB assertions
(`row["provider"] == "gemini"` / `row["purpose"] == "vision"`) are unchanged (INSERT writes `enum.value`).

- [ ] **Step 2: Run — expect FAIL**

Run:
```bash
pytest tests/libs/vision/test_gemini_reader.py::test_gemini_read_parses_and_records_usage \
  tests/libs/llm/test_usage.py -q
```
Expected: FAIL — `ImportError: cannot import name 'LlmPurpose'` (and, once that resolves, the gemini
`is LlmProvider.GEMINI` assertion fails because `_record_usage` still passes `LlmProvider.GEMINI.value`).

- [ ] **Step 3: Add `LlmPurpose`** to `libs/models/enums.py` (after `LlmProvider`):

```python
class LlmPurpose(StrEnum):
    """Why an LLM call was made. Stored as text in call_bot.llm_usage.purpose."""

    VISION = "vision"
```

- [ ] **Step 4: Enum-type `record`** in `libs/llm/usage.py` — add the import and retype the signature;
  apply `.value` at the INSERT params (log fields keep the enums — they render as their value):

```python
from libs.models.enums import LlmProvider, LlmPurpose, Surface
```

```python
    async def record(
        self,
        *,
        provider: LlmProvider,
        surface: Surface,
        contact_id: int | None,
        tokens_in: int,
        tokens_out: int,
        cost_usd: float,
        purpose: LlmPurpose,
    ) -> None:
        try:
            await self._pool.execute(
                """
                INSERT INTO call_bot.llm_usage
                    (provider, surface, contact_id, tokens_in, tokens_out,
                     cost_usd, purpose)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
                """,
                provider.value,
                surface.value,
                contact_id,
                tokens_in,
                tokens_out,
                cost_usd,
                purpose.value,
            )
        except (asyncpg.PostgresError, asyncpg.InterfaceError):
            logger.exception(
                "llm_usage_write_failed", provider=provider, surface=surface
            )
            return
        logger.info(
            "llm_usage_recorded",
            provider=provider,
            surface=surface,
            contact_id=contact_id,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=cost_usd,
            purpose=purpose,
        )
```

- [ ] **Step 5: Update `_record_usage`** in `libs/vision/gemini_reader.py` to pass enum members — add
  `LlmPurpose` to the import and change the `record(...)` call:

```python
from libs.models.enums import LlmProvider, LlmPurpose, Surface
```

```python
        await self._recorder.record(
            provider=LlmProvider.GEMINI,
            surface=surface,
            contact_id=contact_id,
            tokens_in=breakdown.prompt_tok,
            tokens_out=breakdown.candidates_tok + breakdown.thoughts_tok,
            cost_usd=breakdown.cost_usd,
            purpose=LlmPurpose.VISION,
        )
```
(The `logger.info(..., provider=LlmProvider.GEMINI.value, ...)` lines stay unchanged.)

- [ ] **Step 6: Run — expect PASS + mypy clean**

Run:
```bash
pytest tests/libs/llm/test_usage.py tests/libs/vision/test_gemini_reader.py -q
uv run mypy libs/llm/usage.py libs/vision/gemini_reader.py
```
Expected: PASS + no mypy errors.

- [ ] **Step 7: Commit**

```bash
git add libs/models/enums.py libs/llm/usage.py libs/vision/gemini_reader.py \
  tests/libs/llm/test_usage.py tests/libs/vision/test_gemini_reader.py
git commit -m "refactor(conduit-1b): LlmPurpose + enum-type LlmUsageRecorder.record; gemini passes enums"
```

**Definition of Done:** `record` accepts only enum members; the INSERT writes `enum.value` (identical
DB rows: `provider="gemini"`, `surface="lab_operator"`, `purpose="vision"`); `_record_usage` passes
`LlmProvider.GEMINI` + `LlmPurpose.VISION`. **Risk/rollback:** revert.

---

## Task 7 `[P]` — knowledge-sync the four system specs

**Scope note:** sync ONLY the facts 1b changes (+ correct the statements 1b directly falsifies and any
stale path on a line already being edited). Broader 1a-era spec staleness (the Gemini-primary rewrite,
remaining `libs/services/` path references outside the edited lines) is OUT of 1b scope — flag it in the
hand-off as an optional owner cleanup (Task 8).

**Files (Modify only — all four exist, so `test_docs_system_structure.py` stays green):**

- [ ] **Step 1: `docs/system/libs/llm/engine/surfaces.md`**
  - Files section: `libs/services/normalizer_surface.py` → `libs/llm/engine/normalizer_surface.py`;
    add `build_normalizer_config` to the listed symbols.
  - SurfaceConfig section: add `memory_namespace` (the RedisSessionStore namespace when `memory=True`;
    `None` for memory-less surfaces).
  - Replace the "What MED0 ships live" + "What is NOT migrated (decision §0.4)" sections with a current
    "Registered surfaces" note: `DOCUMENT_READER` (`build_document_reader_config`), `LAB_OPERATOR`
    (`build_lab_operator_config`), and — **Conveyor-1b** — `MANAGER_ANALYSES` + `TREATMENT` both built
    from `build_normalizer_config` (one brain, two surfaces; Opus, `tools=""`, `DENY_ALL_FS`, `"norm"`
    memory). Explicitly state the two normalizer Dishka keys + the ≈20 flow injections are UNCHANGED.
  - Tests path: `tests/libs/services/test_normalizer_surface.py` →
    `tests/libs/llm/engine/test_normalizer_surface.py`.

- [ ] **Step 2: `docs/system/apps/potential/normalizer/potential-normalizer-lifecycle.md`**
  - "Model per flow": note the two managers are now constructed from a `SurfaceConfig` via
    `build_normalizer_config` (surfaces `MANAGER_ANALYSES` / `TREATMENT`); the two Dishka keys, Opus,
    and the shared `"norm"` memory namespace are UNCHANGED. Fix the stale engine path
    `libs/services/claude_process_manager.py` → `libs/llm/engine/claude_process_manager.py` on the edited line.

- [ ] **Step 3: `docs/system/apps/potential/llm-normalization.md`**
  - "Two normalizers (both Opus)" + the "Normalizer providers" table row: same note — construction via
    `build_normalizer_config` from `SurfaceConfig`, two DI keys + Opus + `"norm"` memory unchanged.

- [ ] **Step 4: `docs/system/libs/llm/mcp/tools/read-file-service.md`**
  - `DocumentReaderService.read` signature → `read(*, telegram_id, prompt, file_id, surface: Surface)
    -> DocumentFacts`; state the `surface` parameter is the `Surface` enum end-to-end (was `str`).
  - `DocumentFacts` line: add `structured: dict` (already shipped in 1a).
  - Fix the stale paths on edited lines: `libs/services/document_reader.py` →
    `libs/llm/engine/document_reader.py`; `libs/mcp/tools/read_file.py` →
    `libs/llm/mcp/tools/read_file.py`; the provider is `VisionProvider` (`libs/providers/vision.py`).

- [ ] **Step 5: Verify structure + run the docs test**

Run: `pytest tests/libs/docs/test_docs_system_structure.py -q`
Expected: PASS (edits to existing files add/remove no files).

- [ ] **Step 6: Commit**

```bash
git add docs/system/libs/llm/engine/surfaces.md \
  docs/system/apps/potential/normalizer/potential-normalizer-lifecycle.md \
  docs/system/apps/potential/llm-normalization.md \
  docs/system/libs/llm/mcp/tools/read-file-service.md
git commit -m "docs(conduit-1b): sync surfaces/normalizer/read-file specs to SurfaceConfig unification + Surface enum"
```

**Definition of Done:** the four specs describe the shipped 1b reality (normalizer on `SurfaceConfig`;
`surface` is `Surface`); no spec still claims the normalizers are "NOT migrated". **Risk/rollback:** revert.

---

## Task 8 — full verification + `/lint` + hand-off

- [ ] **Step 1: Full suite** (cross-cutting change — `libs/models`, `libs/files`, `libs/llm`,
  `libs/vision`, `apps/potential`):

Run: `pytest tests/`
Expected: the prior green count + the new tests; **0 failed**, no new xfail. (The two `-m vision` bank
tests stay EXCLUDED — do not attempt to run/`fix` them; C6.)

- [ ] **Step 2: `/lint`** — run ruff + mypy + PyCharm diagnostics on the changed files. Fix every
  finding. Confirm `mypy --strict` is clean across all touched source + test files (esp. the
  `memory_namespace` → `RedisSessionStore` narrowing and the enum seams).

- [ ] **Step 3: Carry proposal #7** — if `mcp__ide__getDiagnostics` (PyCharm) is available, run it on
  the 1a+1b diff and fix findings; if unavailable, note it in the hand-off (ruff + mypy still gate).

- [ ] **Step 4: Behaviour-neutrality spot-check** — resolve the two managers in a container (or reuse
  `test_normalizer_brain.py`) and confirm `_model == MODEL_OPUS`, `session_store._surface == "norm"`,
  `pool is DEFAULT_POOL`; confirm no behaviour test changed an assertion value.

- [ ] **Step 5: Hand-off (`dev-hand-off`)** — update `docs/development/handoff/conduit.md`: check the 1b
  Plan box, set `NEXT: Execute`, update the backlog row. Record in the hand-off owner-proposals:
  - **[LOW — for LAB acceptance/cleanup] The two `-m vision` bank tests are stale since 1a** (old
    `DocumentReaderService(reader)` ctor + `.read()` with no `file_id`/`surface`), hidden by the
    `vision` exclusion marker so the green suite never runs them (C6). Fix during the LAB real-vision
    acceptance pass with real FileRef/file_id fixtures.
  - **[LOW — optional] Broader 1a-era doc-staleness** in `surfaces.md` / `read-file-service.md` /
    the potential specs (remaining `libs/services/` path refs, the Gemini-primary rewrite) beyond the
    lines 1b synced (Task 7 scope note).
  - If Task 4 Step 6 found `category`/`source` NOT declared `NOT NULL` — record it here.

- [ ] **Step 6: Commit the hand-off**

```bash
git add docs/development/handoff/conduit.md docs/development/backlog.md
git commit -m "docs(conduit): 1b Plan done → Execute NEXT; hand-off + backlog"
```

**Definition of Done:** full suite green; `/lint` clean; hand-off set to `NEXT: Execute` with the
proposals recorded. **Risk/rollback:** N/A (verification + docs).

---

## Spec-coverage map (design change → task)

| Design change (§3) | Task(s) |
|---|---|
| 1 — `build_normalizer_config` builder + register `MANAGER_ANALYSES`/`TREATMENT` + build FROM config | T1 (builder + `memory_namespace`), T2 (providers + drift-lock + brain test) |
| 2 — author `conductor.md` (not attached) | T3 |
| 3 — enum-type the 1a seams: `FileRecord`/`.source`/`.category` | T4 |
| 3 — enum-type the 1a seams: thread `Surface` | T5 |
| 3 — enum-type the 1a seams: `record` provider/surface/purpose + new `LlmPurpose` | T6 |
| 4 — update the tripped drift-lock + builder/registration tests + vision seam tests | T1 (builder tests), T2 (drift-lock re-point + `test_normalizer_brain`), T4/T5/T6 (seam tests) |
| 5 — knowledge-sync the 4 specs | T7 |
| 6 — carry proposal #7 (PyCharm on the 1a diff) | T8 (Step 3) |

Every 1b requirement maps to a task; no orphan task (each ends in an independently testable green
deliverable). Behaviour-neutrality is enforced by the UNCHANGED behaviour tests (all four scenario E2Es,
both untouched normalizer drift-locks, the `-m vision`-excluded bank tests left alone).

---

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design change (§3) maps to a task (spec-coverage map); terminology
  matches the design + code (`build_normalizer_config`, `memory_namespace`, `SurfaceConfig`,
  `MANAGER_ANALYSES`/`TREATMENT`). The two deviations (C1 field type, C2 `insert` boundary) are
  documented Plan-level refinements, not contradictions.
- [x] COMPLETENESS: PASS — coverage map has no orphan requirement or task; every touched signature's
  call sites were grepped repo-wide (`record`→gemini only; `read`→read_file only; `FileRecord`→model + 2
  tests; `insert`→capture only); every breaking test is enumerated (9 files) and the three
  verified-green are named (read_file_tool tightened as an anchor, conduit_providers, e2e/scenario mocks).
- [x] GRANULARITY: PASS — 8 tasks, each an independently testable green deliverable and reviewer-rejectable;
  the T5/T6 split is justified (C8) and each type-tightening task has a genuine `is <member>` red-green.
- [x] DEPENDENCY: PASS — T1→T2; T3/T4/T5 `[P]`; T6 depends on T5; T7 `[P]`; T8 last. Topologically valid.
  No two-deploy migration to split (1b ships no migration).
- [x] TESTABILITY: PASS — each task states the exact test + run command + expected FAIL/PASS output; the
  pure type-tightenings are anchored on `is`-member assertions (Task 4 coercion, Task 5 read_file forward,
  Task 6 recorder args).
- [x] FRESH-EXECUTOR: PASS — complete code blocks, exact paths, exact commands; no placeholders; the one
  Execute-time check (`category`/`source` NOT NULL) is explicit with a STOP-if-absent instruction.
- [x] SAFETY: PASS — every task's rollback = revert the commit; no irreversible action (no deploy, no
  migration, no push); the coercion fail-loud is intentional and unreachable (C4, confirmed at Execute).
- [N/A] RELOCATIONS: N/A — 1b moves/renames NO file. The signature-change call sites were nonetheless
  swept repo-wide (`record`/`read`/`insert`/`FileRecord`/`surface=`) and every hit is a task step.
- [x] OBSERVABILITY: PASS — no new/changed runtime PATH needs new events; the vision path keeps its
  existing events and the enum renders byte-identically in console AND JSON logs (verified C5); no new
  flow → the `*_started`/`*_completed` drift-lock does not apply.
- [x] ERROR-SURFACING: PASS — no new prod-reachable error path; the one new raise (`FileCategory(bad)`)
  is fail-loud and propagates to the existing `TelegramErrorMiddleware`/webhook-500 machinery (unreachable
  per C4); `record`'s narrow asyncpg swallow is unchanged.
- [x] GROUND-TRUTH: PASS — StrEnum/PEP-695 rendering + coercion proven EMPIRICALLY this session (C5);
  pool identity, `ClaudePoolProvider` presence, single `record`/`read` callers, and the e2e mock override
  are all verified in code and cited; no NEW external lib (context7 skip justified); the sole
  Execute-deferred fact (migration NOT NULL) is explicitly flagged.
- [x] GEMINI-REVIEW: ran on full verbatim plan+rules — 0 confirmed / 1 refuted; cost row in
  gemini-costs.csv ($0.206). The one "critical" was an artifact of the condensed KEY-PROPOSED-CODE
  summary in the review payload (it read "both providers mirror it"); the actual plan Task 2 Step 3 writes
  BOTH providers out in full with `Surface.TREATMENT` + `TreatmentNormalizerProcessManager` (a
  belt-and-suspenders "do NOT copy one for the other" note was added regardless). Its disagreement is a
  helpful CONFIRMATION: xdist isolates the module-global `SURFACES` per worker process → no register race
  (and the `if cfg.surface not in SURFACES` guard covers within-worker repeats).
