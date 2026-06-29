# MED0 Foundation (medtrack conduit, libs/infra) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan
> task-by-task IN MAIN CONTEXT (subagents FORBIDDEN in Execute per `.claude/rules/development-plan.md`).
> Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stand up the shared `libs/` machinery (per-pool Claude concurrency, a surface registry, the
shared `read_file` vision adapter, a two-axis MCP gate, role-scoped advisor history, a forum-topic engine +
group guard, the `laboratory` role + `lab_id` scoping) so every later conduit phase (LAB1→LAB2→LAB3→
MED-DOC→MED-TREAT→MED-OTHER) is *config + a brain file*, not new infrastructure.

**Architecture:** Eight `libs/` deliverables + one `call_bot` migration. NO manager-facing behaviour ships:
no board, no card, no lab/doctor project, no enrolled operator. The one edit on the hot live path (the
per-pool semaphore swap in `claude_process_manager.send`) is behaviour-preserving by a `DEFAULT_POOL`
default; the existing normalizer + QA E2E suites are the regression net. `read_file` ships fully live but no
prod surface calls it (LAB2 is the first caller). Layered + ports-and-adapters: the topic engine and history
builder depend on Protocols that later phases implement; MED0 tests them with in-memory adapters + fakeredis
+ the mock Telegram server.

**Tech Stack:** Python 3.13, aiogram 3.x, Dishka DI, asyncpg + Postgres, redis.asyncio + fakeredis,
APScheduler, `claude_agent_sdk` (Opus vision), structlog, pytest-asyncio (auto mode, xdist loadgroup),
MockTelegramBot.

## Global Constraints

- **NO behaviour ships.** No manager spec, no `SKILL_PROJECTS` change, no `candidate_events` type, no QA
  skill. System docs ONLY, by-topic under `docs/libs/` (+ one under `docs/potential/system/`). (design §1/§9)
- **DO NOT deploy `master`→`main`** — `treatment.md` + `analyses.md` carry unbuilt conduit brain behaviour
  (reuse §8). MED0 stays on master.
- **`DEFAULT_POOL` default keeps every current caller identical** — same cap (2), same shared semaphore.
  No behaviour change on the live Claude path. (design §13)
- **Brains stay English-only (0 Cyrillic). MED0 edits no brain file.** (doctor-operator.md lines 99/102 have
  pre-existing Cyrillic — OUT of MED0 scope; flag for a later brain-fix pass.)
- **`libs/mcp` imports ONLY aiogram / dishka / libs.models** (drift-locked,
  `tests/libs/mcp/test_no_project_import.py`). The `Surface` enum therefore lives in `libs/models/enums.py`
  (next to `ManagerRole`), NOT `libs/services`. (design §5)
- **Bilingual UI** — every group-facing string via `libs.i18n._t(ru, uz)`; UZ verbatim, never invented.
  Hardcoded Russian forbidden except enum values / log event names / exception messages / comments.
- **Structured logging** — `structlog.get_logger(__name__)`; new events snake_case + drift-locked registry;
  no PII secrets; file refs logged as type+size+id, never raw bytes (logging.md §2).
- **Mock parity** — any new Telegram API method production calls must be served by `tests/mock_server/` in
  THIS phase + `/mock-sync` (testing.md mock-parity rule).
- **Migrations** — additive nullable column only; backwards-read compatible (database.md #19); never edit an
  applied migration; next file is `017_*`.
- **Test scope while executing:** `pytest tests/call_bot/ tests/libs/ tests/potential/` (~15s). Full
  `pytest tests/` before any post-work hand-off.

---

## Read before executing — SKILL AUDIT TRAIL (mandatory per development-plan.md)

Read IN MAIN CONTEXT at the Plan step (this session). One-line why per skill; the 15-skill checklist +
mock-telegram-server.

**READ:**
- **python-layered-architecture** — libs-vs-per-surface placement, Protocol ports (topic source, card
  fetcher), monorepo dependency direction; the spine of all 8 deliverables.
- **python-design-patterns** — surface-as-config Strategy (`SurfaceConfig` registry), dict-of-tools registry,
  `read_file` Adapter (one shared vision port), no God class; Singleton via Dishka APP scope for the pools.
- **async-python-patterns** — the per-pool bounded `asyncio.Semaphore` (per-instance, injected, testable);
  APScheduler sweep + fire-and-forget cleanup; `TaskGroup`/`gather` for parallel reads; CancelledError rules.
- **postgres-patterns** — the `lab_id` nullable add + partial index `WHERE lab_id IS NOT NULL`,
  backwards-read compat, `$1` params, correct types (`bigint`).
- **redis-patterns** — topic delete timer + `SET … NX EX` race lock + sweep fallback; catch
  `(ConnectionError, TimeoutError)` separately; fakeredis function-scoped fixtures, `decode_responses=True`.
- **telegram-features** — forum topics (`createForumTopic`/`deleteForumTopic`/`hideGeneralForumTopic`),
  `can_manage_topics`, the `THREAD_NOT_FOUND`/`message thread not found` error-string handling, callback
  toast (`answer(show_alert=True)`), mock parity.
- **error-handling-patterns** — defensive JSON parse (EAFP, narrow except), delete-fail handling (catch
  `TelegramBadRequest`, branch on substring), no silent failure, `raise … from e`, log-OR-raise.
- **structured-logging** — new events + drift-locked registry, `contextvars`, no PII, file ref as type+id.
- **python-testing-strategies** — isolation tests for libs units, `AsyncMock(spec=…)`, factory fixtures,
  Dishka `TestProvider`, no sleep.
- **test-quality** — mutation/property coverage for the defensive parser, the scope allow-lists, and the
  scoping resolver (the three pieces with real branching logic).
- **mock-telegram-server** (project skill) — `ChatState` forum storage, handler+route pattern, mock-feature
  test, `/mock-sync` for the two new methods.

**SKIPPED (proof):**
- **python-performance** — no hot loop / large-data structure introduced: the registry is a tiny `dict`, the
  history slice is a bounded per-cycle list, the per-pool semaphore is a correctness primitive not a perf
  optimization.
- **fastapi-patterns** — no new HTTP route (webhook surface unchanged).
- **docker-patterns / docker-networking-images** — no `compose`/`Dockerfile`/image/network change in MED0;
  `ffmpeg` + local Bot API arrive at LAB2.
- **telegram-webapp / ios-* / webapp-* / mobile-form-ux / js-* / vanilla-js** — no Mini App surface.

---

## File Structure

| Path | Responsibility | New/Edit |
|---|---|---|
| `libs/services/claude_pool.py` | `ClaudePool` value object + `DEFAULT_POOL` + `DEFAULT_CONCURRENCY` | new |
| `libs/services/claude_process_manager.py` | take `pool: ClaudePool=DEFAULT_POOL`; `send()` uses `self._pool._sem`; `pool` log field | edit |
| `libs/models/enums.py` | `Surface` StrEnum + `ManagerRole.LABORATORY` | edit |
| `libs/mcp/registry.py` | `AssistantTool.surfaces`, `ToolContext.surface` | edit |
| `libs/mcp/server.py` | `_tool_visible(tool, ctx)` two-axis predicate; filter + double-lock use it | edit |
| `libs/services/normalizer_surface.py` | `SurfaceConfig` + `SURFACES` registry (DOCUMENT_READER live) | new |
| `libs/services/document_reader.py` | `DocumentReaderService` + `DocumentFacts` + defensive parse | new |
| `libs/mcp/tools/__init__.py` | package marker | new |
| `libs/mcp/tools/read_file.py` | `read_file` tool (self-registers, surface-gated) | new |
| `potential/services/advisor_context.py` | `HistoryScope` + per-scope slices + manager default | edit |
| `libs/services/topic_service.py` | forum-topic lifecycle engine + sweep + `OverdueTopicSource` Protocol | new |
| `libs/middleware/feature/topic_group_guard.py` | generic group guard (toast + delete junk) | new |
| `libs/templates/topic_group.py` | bilingual guard texts | new |
| `libs/models/manager.py` | `lab_id: int \| None = None` | edit |
| `db/migrations/call_bot/017_managers_lab_id.sql` | `ADD COLUMN lab_id` + partial index | new |
| `libs/config.py` | `Settings.document_reader_project_path` | edit |
| `libs/lab_registry.py` | `LabConfig` + `LAB_REGISTRY` (config) + `lab_surface_allowed()` resolver | new |
| `libs/providers/claude_pools.py` | `ClaudePoolProvider` (default→`DEFAULT_POOL`, lab) + `DocumentReaderProvider` | new |
| `libs/providers/__init__.py` | add the two new providers to `get_libs_providers()` | edit |
| `scripts/setup_surface.sh` | generic per-surface bundle builder; wire `DOCUMENT_READER` | new |
| `tests/mock_server/chat_state.py` | `delete_forum_topic` + `hide_general_forum_topic` state | edit |
| `tests/mock_server/methods/forum.py` | `handle_delete_forum_topic` + `handle_hide_general_forum_topic` | edit |
| `tests/mock_server/server.py` | route the two methods | edit |
| `docs/libs/claude/pool.md`, `docs/libs/claude/surfaces.md`, `docs/libs/vision/read-file-service.md`, `docs/libs/mcp/surface-gate.md`, `docs/libs/topics/topic-service.md`, `docs/libs/topics/group-guard.md`, `docs/libs/access/laboratory-role.md`, `docs/potential/system/normalizer/history-scoping.md` | system docs (by topic) | new |
| `docs/<project>/logging-events.md` (relevant registries) | new structlog events | edit |
| `tests/libs/...`, `tests/potential/...`, `tests/call_bot/...`, `tests/mock_server/tests/...` | unit + isolation tests | new |

---

## Task 1: `ClaudePool` value object

**Files:**
- Create: `libs/services/claude_pool.py`
- Test: `tests/libs/services/test_claude_pool.py`

**Interfaces:**
- Produces: `ClaudePool(name: str, _sem: asyncio.Semaphore)` frozen dataclass; module constants
  `DEFAULT_CONCURRENCY: int = 2` and `DEFAULT_POOL: ClaudePool = ClaudePool("default", asyncio.Semaphore(2))`.

- [ ] **Step 1: Write the failing test**

```python
# tests/libs/services/test_claude_pool.py
import asyncio

import pytest

from libs.services.claude_pool import DEFAULT_CONCURRENCY, DEFAULT_POOL, ClaudePool


def test_default_pool_named_and_capped():
    assert DEFAULT_POOL.name == "default"
    assert DEFAULT_CONCURRENCY == 2
    assert DEFAULT_POOL._sem._value == 2


def test_pool_is_frozen():
    pool = ClaudePool("lab", asyncio.Semaphore(2))
    with pytest.raises(AttributeError):
        pool.name = "x"  # type: ignore[misc]


async def test_cap_one_pool_serializes_under_barrier():
    """Acceptance §1: same pool at cap serializes; the second waiter blocks
    until the first releases."""
    pool = ClaudePool("t", asyncio.Semaphore(1))
    order: list[str] = []
    first_holds = asyncio.Event()
    release_first = asyncio.Event()

    async def first() -> None:
        async with pool._sem:
            order.append("first-in")
            first_holds.set()
            await release_first.wait()
            order.append("first-out")

    async def second() -> None:
        await first_holds.wait()
        async with pool._sem:
            order.append("second-in")

    async with asyncio.TaskGroup() as tg:
        tg.create_task(first())
        t2 = tg.create_task(second())
        await first_holds.wait()
        await asyncio.sleep(0)
        assert "second-in" not in order  # blocked at the cap
        release_first.set()
        await t2

    assert order == ["first-in", "first-out", "second-in"]


async def test_two_pools_run_concurrently():
    """Acceptance §1: distinct pools do NOT block each other."""
    a = ClaudePool("a", asyncio.Semaphore(1))
    b = ClaudePool("b", asyncio.Semaphore(1))
    both_in = asyncio.Event()
    count = 0

    async def hold(pool: ClaudePool) -> None:
        nonlocal count
        async with pool._sem:
            count += 1
            if count == 2:
                both_in.set()
            await both_in.wait()

    async with asyncio.timeout(2):
        async with asyncio.TaskGroup() as tg:
            tg.create_task(hold(a))
            tg.create_task(hold(b))
    assert count == 2
```

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/libs/services/test_claude_pool.py -v`
Expected: FAIL — `ModuleNotFoundError: libs.services.claude_pool`.

- [ ] **Step 3: Write the implementation**

```python
# libs/services/claude_pool.py
"""Per-pool Claude concurrency (design §2 / reuse §1.2).

A bounded `asyncio.Semaphore` is the right primitive to cap the CLI fleet (each
question spawns a ~200-400 MB process inside a 2 GiB cgroup). Lifting it out of
module scope into an INJECTED value object — one pool per surface group — stops
the lab/doctor bulk `read_file` reads from starving the manager-facing
normalizer, and makes serialization unit-testable without touching module state
(async-python-patterns: per-instance dependency, not a global).
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

# Fleet cap PER POOL: the 3rd simultaneous question on a pool queues behind the
# waiting animation for a few seconds (design §9.1/§11). Was the old module
# global `_QUERY_CONCURRENCY`.
DEFAULT_CONCURRENCY: int = 2


@dataclass(frozen=True, slots=True)
class ClaudePool:
    """A named concurrency pool. `name` is a log field + DI key discriminator;
    `_sem` is the one bounded semaphore shared by every manager on this pool."""

    name: str
    _sem: asyncio.Semaphore


# The single shared "default" pool. EVERY direct `ClaudeProcessManager(...)`
# construction (qa, normalizer providers, tests) defaults to THIS instance, so
# they keep one shared cap — behaviour identical to the old module global.
DEFAULT_POOL: ClaudePool = ClaudePool("default", asyncio.Semaphore(DEFAULT_CONCURRENCY))
```

- [ ] **Step 4: Run, verify it passes**

Run: `pytest tests/libs/services/test_claude_pool.py -v`
Expected: PASS (4 tests).

- [ ] **Step 5: Commit**

```bash
git add libs/services/claude_pool.py tests/libs/services/test_claude_pool.py
git commit -m "feat(libs/claude): ClaudePool value object + DEFAULT_POOL (MED0 D1)"
```

---

## Task 2: Engine takes a pool — swap the module-global semaphore

**Files:**
- Modify: `libs/services/claude_process_manager.py` (remove `_QUERY_CONCURRENCY`/`_QUERY_SEMAPHORE`
  lines 42-45; `__init__` lines 82-101; `send()` line 200; `claude_process_started` log lines 206-213)
- Test: `tests/libs/services/test_claude_process_manager.py` (extend)

**Interfaces:**
- Consumes: `ClaudePool`, `DEFAULT_POOL` (Task 1).
- Produces: `ClaudeProcessManager(..., pool: ClaudePool = DEFAULT_POOL)`; new `_pool` slot;
  `send()` body acquires `self._pool._sem`; `claude_process_started` event gains `pool=self._pool.name`.

- [ ] **Step 1: Write the failing test** (append to existing test module)

```python
# tests/libs/services/test_claude_process_manager.py — append
from libs.services.claude_pool import DEFAULT_POOL, ClaudePool
from libs.services.claude_process_manager import ClaudeProcessManager


def test_manager_defaults_to_shared_default_pool():
    mgr = ClaudeProcessManager(cwd="/tmp")
    assert mgr._pool is DEFAULT_POOL  # same shared semaphore as every caller


def test_manager_accepts_an_injected_pool():
    import asyncio

    lab = ClaudePool("lab", asyncio.Semaphore(2))
    mgr = ClaudeProcessManager(cwd="/tmp", pool=lab)
    assert mgr._pool is lab
    assert mgr._pool is not DEFAULT_POOL
```

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/libs/services/test_claude_process_manager.py -k pool -v`
Expected: FAIL — `ClaudeProcessManager` has no attribute `_pool` / unexpected kwarg `pool`.

- [ ] **Step 3: Edit the engine**

In `libs/services/claude_process_manager.py`:

3a. Replace the module-global semaphore block (lines ~42-45) with an import. Delete:
```python
_QUERY_CONCURRENCY: int = 2
_QUERY_SEMAPHORE = asyncio.Semaphore(_QUERY_CONCURRENCY)
```
and the two-line `# RAM cap …` comment above them, then add near the other imports:
```python
from libs.services.claude_pool import DEFAULT_POOL, ClaudePool
```

3b. Add `_pool` to `__slots__` (keep alphabetical):
```python
    __slots__ = (
        "_active",
        "_cwd",
        "_max_turns",
        "_model",
        "_pending_stops",
        "_pool",
        "_store",
        "_tools",
    )
```

3c. Add the `pool` parameter to `__init__` (after `session_store`) and store it:
```python
    def __init__(
        self,
        cwd: str,
        *,
        max_turns: int | None = 3,
        tools: str = "",
        model: ClaudeModel = MODEL_SONNET,
        session_store: RedisSessionStore | None = None,
        pool: ClaudePool = DEFAULT_POOL,
    ) -> None:
        # `pool` caps the CLI fleet for this surface group (design §2). The
        # DEFAULT_POOL default keeps every existing caller on the one shared cap
        # — behaviour-identical to the old module-global semaphore.
        ...
        self._store = session_store
        self._pool = pool
        self._active = set()
        self._pending_stops = set()
```

3d. In `send()`, swap the acquire (line ~200):
```python
            async with self._pool._sem:
```

3e. Add the pool discriminator to the `claude_process_started` log (design §10):
```python
                logger.info(
                    "claude_process_started",
                    tid=telegram_id,
                    model=self._model,
                    pool=self._pool.name,
                    resumed=resume_sid is not None,
                    sid=resume_sid,
                    question=question,
                )
```

- [ ] **Step 4: Run the new tests + the full engine suite (regression net)**

Run: `pytest tests/libs/services/test_claude_process_manager.py tests/libs/services/test_process_manager_mcp.py tests/qa/services/test_qa_process_manager.py -v`
Expected: PASS — new pool tests green, all existing green (behaviour unchanged).

- [ ] **Step 5: Commit**

```bash
git add libs/services/claude_process_manager.py tests/libs/services/test_claude_process_manager.py
git commit -m "refactor(libs/claude): per-pool concurrency — inject ClaudePool, drop module semaphore (MED0 D1)"
```

---

## Task 3: `Surface` enum + `ManagerRole.LABORATORY`

**Files:**
- Modify: `libs/models/enums.py` (lines 6-13 — `ManagerRole`; add `Surface` after it)
- Test: `tests/libs/models/test_enums.py` (extend)

**Interfaces:**
- Produces: `ManagerRole.LABORATORY == "laboratory"`; `Surface` StrEnum with members
  `MANAGER_ANALYSES, TREATMENT, LAB_OPERATOR, DOCTOR_OPERATOR, DOCUMENT_READER, QA`.

- [ ] **Step 1: Write the failing test**

```python
# tests/libs/models/test_enums.py — append
from libs.models.enums import ManagerRole, Surface


def test_laboratory_role_value():
    assert ManagerRole.LABORATORY == "laboratory"
    assert ManagerRole("laboratory") is ManagerRole.LABORATORY


def test_surface_members():
    assert Surface.DOCUMENT_READER == "document_reader"
    assert {s.value for s in Surface} == {
        "manager_analyses",
        "treatment",
        "lab_operator",
        "doctor_operator",
        "document_reader",
        "qa",
    }
```

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/libs/models/test_enums.py -k "laboratory or surface" -v`
Expected: FAIL — `Surface` undefined / `ManagerRole` has no `LABORATORY`.

- [ ] **Step 3: Edit `libs/models/enums.py`**

Add `LABORATORY` to `ManagerRole`:
```python
class ManagerRole(StrEnum):
    """Manager roles — stored as text in public.managers."""

    OWNER = "owner"
    MANAGER = "manager"
    TRAINEE = "trainee"
    ACCOUNTANT = "accountant"
    # Lab operator — an EXTERNAL partner authorized on the bot with ZERO manager
    # powers; bounded to one lab via managers.lab_id + TopicGroupGuard (design §8).
    LABORATORY = "laboratory"
```

Add `Surface` directly after `ManagerRole` (so `libs/mcp` can import it without crossing the
aiogram/dishka/libs.models boundary — design §5):
```python
class Surface(StrEnum):
    """Which BRAIN is running. The MCP gate's second axis (design §5) and the
    `SurfaceConfig` registry key. Conduit tools are gated by surface, not by the
    human's role."""

    MANAGER_ANALYSES = "manager_analyses"
    TREATMENT = "treatment"
    LAB_OPERATOR = "lab_operator"
    DOCTOR_OPERATOR = "doctor_operator"   # 1st & 2nd — same brain, role in STATE
    DOCUMENT_READER = "document_reader"   # the read_file spawn TARGET — LIVE in MED0
    QA = "qa"
```

- [ ] **Step 4: Run, verify it passes**

Run: `pytest tests/libs/models/test_enums.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/models/enums.py tests/libs/models/test_enums.py
git commit -m "feat(libs/models): Surface enum + ManagerRole.LABORATORY (MED0 D7/D2)"
```

---

## Task 4: MCP registry — surface axis fields

**Files:**
- Modify: `libs/mcp/registry.py` (`ToolContext` lines 39-53; `AssistantTool` lines 59-70; TYPE_CHECKING
  import lines 14-19)
- Test: `tests/libs/mcp/test_registry.py` (extend)

**Interfaces:**
- Consumes: `Surface` (Task 3).
- Produces: `ToolContext.surface: Surface | None = None`; `AssistantTool.surfaces: frozenset[Surface] =
  frozenset()`.

- [ ] **Step 1: Write the failing test**

```python
# tests/libs/mcp/test_registry.py — append
from libs.models.enums import Surface


def test_assistant_tool_defaults_surfaces_empty():
    from libs.mcp.registry import AssistantTool

    tool = AssistantTool(
        name="t", description="d", input_schema={}, roles=frozenset(), run=_noop_run
    )
    assert tool.surfaces == frozenset()


def test_tool_context_defaults_surface_none(make_tool_context):
    ctx = make_tool_context()  # existing fixture in this module / conftest
    assert ctx.surface is None
```

(If `make_tool_context` / `_noop_run` are not already present in this test module, copy the minimal
constructors from the existing `test_registry.py` / `test_server.py` — they build a `ToolContext` with a
dummy `Bot` + container and a `run` coroutine returning `{"content": []}`.)

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/libs/mcp/test_registry.py -k "surface" -v`
Expected: FAIL — `AssistantTool` has no field `surfaces` / `ToolContext` has no `surface`.

- [ ] **Step 3: Edit `libs/mcp/registry.py`**

3a. Extend the TYPE_CHECKING import:
```python
    from libs.models.enums import ManagerRole, Surface
```

3b. Add `surface` to `ToolContext` (after `signals`):
```python
@dataclass(frozen=True, slots=True)
class ToolContext:
    ...
    telegram_id: int
    role: ManagerRole
    bot: Bot
    container: AsyncContainer
    signals: ToolSignals = field(default_factory=ToolSignals)
    # Second gate axis (design §5): which BRAIN is running. None = the QA path
    # (role-gated). A conduit surface sets it; the gate then checks `surfaces`.
    surface: Surface | None = None
```

3c. Add `surfaces` to `AssistantTool` (after `roles`):
```python
@dataclass(frozen=True, slots=True)
class AssistantTool:
    name: str
    description: str
    input_schema: dict[str, Any]
    roles: frozenset[ManagerRole]
    run: ToolRun
    # Surface gate (design §5): empty = NOT surface-gated (role-gated QA tools).
    # A conduit tool lists the CALLER surfaces that may see it.
    surfaces: frozenset[Surface] = frozenset()
```

- [ ] **Step 4: Run, verify it passes**

Run: `pytest tests/libs/mcp/test_registry.py -v`
Expected: PASS (existing role tests still green — defaults are additive).

- [ ] **Step 5: Commit**

```bash
git add libs/mcp/registry.py tests/libs/mcp/test_registry.py
git commit -m "feat(libs/mcp): add surface axis fields to AssistantTool + ToolContext (MED0 D4)"
```

---

## Task 5: MCP server — two-axis visibility + double-lock

**Files:**
- Modify: `libs/mcp/server.py` (add `_tool_visible`; use it at the filter line 28 and the double-lock
  line 42)
- Test: `tests/libs/mcp/test_server.py` (extend)

**Interfaces:**
- Consumes: `AssistantTool.surfaces`, `ToolContext.surface` (Task 4).
- Produces: module function `_tool_visible(tool: AssistantTool, ctx: ToolContext) -> bool` =
  `(ctx.surface is not None and ctx.surface in tool.surfaces) or (ctx.surface is None and ctx.role in
  tool.roles)`. `build_assistant_server` filters AND the wrapped handler double-locks on this predicate.

- [ ] **Step 1: Write the failing test**

```python
# tests/libs/mcp/test_server.py — append
from libs.models.enums import ManagerRole, Surface
from libs.mcp.registry import AssistantTool, clear_registry, register_tool
from libs.mcp.server import _tool_visible, build_assistant_server


async def _ok_run(args, ctx):
    return {"content": [{"type": "text", "text": "ok"}]}


def _surface_tool():
    return AssistantTool(
        name="read_file_x", description="d", input_schema={}, roles=frozenset(),
        run=_ok_run, surfaces=frozenset({Surface.DOCUMENT_READER}),
    )


def _role_tool():
    return AssistantTool(
        name="report_x", description="d", input_schema={},
        roles=frozenset({ManagerRole.OWNER}), run=_ok_run,
    )


def test_surface_tool_visible_only_under_its_surface(make_tool_context):
    tool = _surface_tool()
    in_surface = make_tool_context(role=ManagerRole.LABORATORY, surface=Surface.DOCUMENT_READER)
    foreign = make_tool_context(role=ManagerRole.LABORATORY, surface=Surface.QA)
    role_only = make_tool_context(role=ManagerRole.OWNER, surface=None)
    assert _tool_visible(tool, in_surface) is True
    assert _tool_visible(tool, foreign) is False
    assert _tool_visible(tool, role_only) is False


def test_role_tool_unchanged_under_surface_none(make_tool_context):
    tool = _role_tool()
    owner = make_tool_context(role=ManagerRole.OWNER, surface=None)
    other = make_tool_context(role=ManagerRole.MANAGER, surface=None)
    under_surface = make_tool_context(role=ManagerRole.OWNER, surface=Surface.DOCUMENT_READER)
    assert _tool_visible(tool, owner) is True
    assert _tool_visible(tool, other) is False
    assert _tool_visible(tool, under_surface) is False  # surface set → role axis ignored


def test_build_server_filters_by_surface(make_tool_context):
    clear_registry()
    register_tool(_surface_tool())
    server, names = build_assistant_server(
        make_tool_context(role=ManagerRole.LABORATORY, surface=Surface.DOCUMENT_READER)
    )
    assert names == ["mcp__assistant__read_file_x"]
    server2, names2 = build_assistant_server(
        make_tool_context(role=ManagerRole.LABORATORY, surface=Surface.QA)
    )
    assert server2 is None and names2 == []
    clear_registry()
```

Ensure `make_tool_context` accepts `role=` and `surface=` kwargs (extend the existing helper/fixture in
`tests/libs/mcp/conftest.py` or this module if it doesn't already).

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/libs/mcp/test_server.py -k "surface or role_tool_unchanged" -v`
Expected: FAIL — `_tool_visible` undefined / filter still role-only.

- [ ] **Step 3: Edit `libs/mcp/server.py`**

Add the predicate above `build_assistant_server`:
```python
def _tool_visible(tool: AssistantTool, ctx: ToolContext) -> bool:
    """Two-axis gate (design §5): a surface ctx checks the surface set; a
    role-only ctx (surface=None, the QA path) checks roles. A surface-gated tool
    (roles=∅) is therefore invisible to a role-only ctx, and a role-gated tool
    (surfaces=∅) is invisible under any foreign surface."""
    if ctx.surface is not None:
        return ctx.surface in tool.surfaces
    return ctx.role in tool.roles
```

Use it at the filter:
```python
    visible = [t for t in all_tools() if _tool_visible(t, ctx)]
```

And replace the double-lock inside `_handler`:
```python
            if not _tool_visible(_at, _ctx):
                logger.warning(
                    "mcp_tool_denied",
                    tool=_at.name,
                    role=_ctx.role.value,
                    surface=_ctx.surface.value if _ctx.surface is not None else None,
                )
                return {
                    "content": [{"type": "text", "text": "forbidden"}],
                    "is_error": True,
                }
```

- [ ] **Step 4: Run, verify it passes**

Run: `pytest tests/libs/mcp/ -v`
Expected: PASS — new surface tests green; existing role-gate tests green (role path unchanged).

- [ ] **Step 5: Commit**

```bash
git add libs/mcp/server.py tests/libs/mcp/test_server.py tests/libs/mcp/conftest.py
git commit -m "feat(libs/mcp): two-axis (role+surface) visibility + double-lock (MED0 D4)"
```

---

## Task 6: `SurfaceConfig` + `SURFACES` registry

**Files:**
- Create: `libs/services/normalizer_surface.py`
- Test: `tests/libs/services/test_normalizer_surface.py`

**Interfaces:**
- Consumes: `Surface` (Task 3), `ClaudePool` (Task 1).
- Produces: frozen `SurfaceConfig(surface, bundle_dir, output_language, tools, pool, memory)`;
  `register_surface(cfg: SurfaceConfig) -> None`; `surface_config(s: Surface) -> SurfaceConfig`;
  `build_document_reader_config(bundle_dir: str, lab_pool: ClaudePool) -> SurfaceConfig` (the one row MED0
  ships live).

- [ ] **Step 1: Write the failing test**

```python
# tests/libs/services/test_normalizer_surface.py
import asyncio

import pytest

from libs.models.enums import Surface
from libs.services.claude_pool import ClaudePool
from libs.services.normalizer_surface import (
    SurfaceConfig,
    build_document_reader_config,
    surface_config,
)


def test_document_reader_config_shape():
    lab = ClaudePool("lab", asyncio.Semaphore(2))
    cfg = build_document_reader_config(bundle_dir="/srv/document-reader", lab_pool=lab)
    assert cfg.surface is Surface.DOCUMENT_READER
    assert cfg.bundle_dir == "/srv/document-reader"
    assert cfg.pool is lab
    assert cfg.memory is False            # one-shot, no session store
    assert cfg.output_language is None    # facts only; language is irrelevant
    assert cfg.tools == "default"         # SDK built-in vision (file read)


def test_registry_resolves_registered_surface():
    lab = ClaudePool("lab", asyncio.Semaphore(2))
    cfg = build_document_reader_config(bundle_dir="/d", lab_pool=lab)
    from libs.services import normalizer_surface as ns

    ns.SURFACES.clear()
    ns.register_surface(cfg)
    assert surface_config(Surface.DOCUMENT_READER) is cfg


def test_unregistered_surface_raises():
    from libs.services import normalizer_surface as ns

    ns.SURFACES.clear()
    with pytest.raises(KeyError):
        surface_config(Surface.LAB_OPERATOR)
```

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/libs/services/test_normalizer_surface.py -v`
Expected: FAIL — module missing.

- [ ] **Step 3: Write the implementation**

```python
# libs/services/normalizer_surface.py
"""Surface = DATA (design §3 / reuse §1.3). A surface is one registry row that
drives the engine (cwd/tools/pool/memory), the per-surface setup-script bundle,
and (via Surface) the MCP gate. Adding a partner group later = one row + one
brain file, not a new ClaudeProcessManager subclass.

MED0 registers ONLY `DOCUMENT_READER` live; later phases add their own rows. The
existing `NormalizerProcessManager` / `TreatmentNormalizerProcessManager`
subclasses are NOT migrated here (decision §0.4) — they keep running unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass

from libs.models.enums import Surface
from libs.services.claude_pool import ClaudePool


@dataclass(frozen=True, slots=True)
class SurfaceConfig:
    surface: Surface
    bundle_dir: str             # cwd = the brain bundle the setup-script built
    output_language: str | None  # "uz" lab · "ru" doctor · None = OUTPUT-LANGUAGE per UI lang
    tools: str                  # SDK built-in preset: "" none · "default" all · "WebSearch"
    pool: ClaudePool            # default vs lab
    memory: bool                # session_store on? (read_file = memory-less one-shot)


SURFACES: dict[Surface, SurfaceConfig] = {}


def register_surface(cfg: SurfaceConfig) -> None:
    if cfg.surface in SURFACES:
        raise ValueError(f"surface {cfg.surface!r} already registered")
    SURFACES[cfg.surface] = cfg


def surface_config(surface: Surface) -> SurfaceConfig:
    return SURFACES[surface]


def build_document_reader_config(
    *, bundle_dir: str, lab_pool: ClaudePool
) -> SurfaceConfig:
    """The one shared vision adapter's surface (design §3/§4): the read_file
    spawn TARGET. Memory-less one-shot per file, on the lab pool, SDK built-in
    vision enabled so the document-reader brain can read the image/PDF directly."""
    return SurfaceConfig(
        surface=Surface.DOCUMENT_READER,
        bundle_dir=bundle_dir,
        output_language=None,
        tools="default",
        pool=lab_pool,
        memory=False,
    )
```

Adjust the `build_document_reader_config` call sites/tests to keyword-only (`*,`) — the test above already
uses kwargs.

- [ ] **Step 4: Run, verify it passes**

Run: `pytest tests/libs/services/test_normalizer_surface.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/services/normalizer_surface.py tests/libs/services/test_normalizer_surface.py
git commit -m "feat(libs/claude): SurfaceConfig + SURFACES registry, DOCUMENT_READER row (MED0 D2)"
```

---

## Task 7: `DocumentReaderService` + defensive parse

**Files:**
- Create: `libs/services/document_reader.py`
- Test: `tests/libs/services/test_document_reader.py`

**Interfaces:**
- Consumes: a `ClaudeProcessManager` on the DOCUMENT_READER surface (lab pool, memory-less).
- Produces: frozen `DocumentFacts(doc_type: str, fields: dict[str, str], parse_ok: bool, raw: str)`;
  module function `parse_document_reply(text: str) -> DocumentFacts`;
  `DocumentReaderService(reader_manager).read(*, telegram_id: int, prompt: str) -> DocumentFacts`.

- [ ] **Step 1: Write the failing test**

```python
# tests/libs/services/test_document_reader.py
from unittest.mock import AsyncMock

import pytest

from libs.services.claude_process_manager import ClaudeProcessManager, StreamEvent
from libs.services.document_reader import (
    DocumentFacts,
    DocumentReaderService,
    parse_document_reply,
)


@pytest.mark.parametrize(
    "raw",
    [
        '{"doc_type": "analysis_form", "fields": {"name": "Karimova", "hemoglobin": "120"}}',
        '```json\n{"doc_type": "analysis_form", "fields": {"name": "Karimova", "hemoglobin": "120"}}\n```',
        'Here is the result:\n```\n{"doc_type":"analysis_form","fields":{"name":"Karimova","hemoglobin":"120"}}\n```',
    ],
)
def test_parse_recovers_fenced_and_prefixed_json(raw):
    facts = parse_document_reply(raw)
    assert facts.parse_ok is True
    assert facts.doc_type == "analysis_form"
    assert facts.fields["hemoglobin"] == "120"


@pytest.mark.parametrize("raw", ["", "not json at all", "{broken", "[]", "null"])
def test_parse_survives_malformed_reply(raw):
    facts = parse_document_reply(raw)
    assert facts.parse_ok is False
    assert facts.doc_type == "unreadable"
    assert facts.fields == {}
    assert facts.raw == raw


async def test_read_streams_then_parses():
    mgr = AsyncMock(spec=ClaudeProcessManager)

    async def _gen(*_a, **_k):
        yield StreamEvent(kind="end", text='{"doc_type": "passport", "fields": {"dob": "1998-05-25"}}')

    mgr.send.side_effect = _gen
    svc = DocumentReaderService(mgr)
    facts = await svc.read(telegram_id=111, prompt="read this passport")

    assert facts == DocumentFacts(
        doc_type="passport", fields={"dob": "1998-05-25"}, parse_ok=True,
        raw='{"doc_type": "passport", "fields": {"dob": "1998-05-25"}}',
    )
    # memory-less one-shot: remember=False, no tool_context
    _, kwargs = mgr.send.call_args
    assert kwargs["remember"] is False


async def test_read_on_stream_error_returns_unreadable():
    mgr = AsyncMock(spec=ClaudeProcessManager)

    async def _gen(*_a, **_k):
        yield StreamEvent(kind="error", text="timeout")

    mgr.send.side_effect = _gen
    svc = DocumentReaderService(mgr)
    facts = await svc.read(telegram_id=111, prompt="x")
    assert facts.parse_ok is False
    assert facts.doc_type == "unreadable"
```

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/libs/services/test_document_reader.py -v`
Expected: FAIL — module missing.

- [ ] **Step 3: Write the implementation**

```python
# libs/services/document_reader.py
"""The ONE shared vision adapter (ports & adapters, design §4 / reuse §1.4/§3).

Every surface (manager passport/receipts, lab forms, doctor documents) reads
documents through this one service → one document-reader brain, never a
per-surface copy. Each file is read in a FRESH isolated session (`remember=False`)
on the DOCUMENT_READER surface (lab pool, vision on): cheap (each image read
once) and accurate (no cross-file value mix-ups).

Opus JSON is NOT guaranteed (design §3.6) → defensive parse: strip ```json
fences, find the JSON object, `json.loads`; on ANY failure return a structured
`unreadable` fact — never crash, never a silent empty success.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import structlog

if TYPE_CHECKING:
    from libs.services.claude_process_manager import ClaudeProcessManager

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class DocumentFacts:
    doc_type: str
    fields: dict[str, str] = field(default_factory=dict)
    parse_ok: bool = False
    raw: str = ""


def _extract_json_block(text: str) -> str:
    """Strip a ```json … ``` (or bare ```) fence, else take the outermost
    {...} span. Returns "" when no object-looking span exists."""
    stripped = text.strip()
    if "```" in stripped:
        # take the content of the first fenced block
        inner = stripped.split("```", 2)
        if len(inner) >= 2:
            body = inner[1]
            body = body.removeprefix("json").strip()
            stripped = body
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start == -1 or end == -1 or end < start:
        return ""
    return stripped[start : end + 1]


def parse_document_reply(text: str) -> DocumentFacts:
    block = _extract_json_block(text)
    if block:
        try:
            data = json.loads(block)
        except (ValueError, TypeError):
            data = None
        if isinstance(data, dict):
            doc_type = str(data.get("doc_type") or "unknown")
            raw_fields = data.get("fields")
            fields = (
                {str(k): str(v) for k, v in raw_fields.items()}
                if isinstance(raw_fields, dict)
                else {}
            )
            return DocumentFacts(doc_type=doc_type, fields=fields, parse_ok=True, raw=text)
    return DocumentFacts(doc_type="unreadable", fields={}, parse_ok=False, raw=text)


class DocumentReaderService:
    __slots__ = ("_mgr",)

    def __init__(self, reader_manager: ClaudeProcessManager) -> None:
        self._mgr = reader_manager

    async def read(self, *, telegram_id: int, prompt: str) -> DocumentFacts:
        # design §10: NEVER log raw bytes; log a facts summary + parse flag.
        logger.info("document_read_started", tid=telegram_id)
        answer = ""
        errored = False
        async for ev in self._mgr.send(telegram_id, prompt, remember=False):
            if ev.kind == "end":
                answer = ev.text
            elif ev.kind == "error":
                errored = True
        if errored and not answer:
            logger.warning("document_read_parse_failed", tid=telegram_id, reason="stream_error")
            return DocumentFacts(doc_type="unreadable", parse_ok=False, raw="")
        facts = parse_document_reply(answer)
        if not facts.parse_ok:
            logger.warning("document_read_parse_failed", tid=telegram_id, raw_len=len(answer))
        logger.info(
            "document_read_completed",
            tid=telegram_id,
            doc_type=facts.doc_type,
            parse_ok=facts.parse_ok,
            field_count=len(facts.fields),
        )
        return facts
```

- [ ] **Step 4: Run, verify it passes**

Run: `pytest tests/libs/services/test_document_reader.py -v`
Expected: PASS (8 cases).

- [ ] **Step 5: Commit**

```bash
git add libs/services/document_reader.py tests/libs/services/test_document_reader.py
git commit -m "feat(libs/vision): DocumentReaderService + defensive document parse (MED0 D3)"
```

---

## Task 8: `read_file` MCP tool (self-registering, surface-gated)

**Files:**
- Create: `libs/mcp/tools/__init__.py`, `libs/mcp/tools/read_file.py`
- Test: `tests/libs/mcp/test_read_file_tool.py`

**Interfaces:**
- Consumes: `register_tool`, `AssistantTool`, `ToolContext`, `ToolResult` (registry); `DocumentReaderService`
  (Task 7); `Surface` (Task 3).
- Produces: a registered tool named `read_file`, `surfaces={LAB_OPERATOR, DOCTOR_OPERATOR, MANAGER_ANALYSES}`,
  `roles=∅`; its `run` resolves `DocumentReaderService` from `ctx.container` (APP parent) and returns the
  facts as a JSON text block.

- [ ] **Step 1: Write the failing test**

```python
# tests/libs/mcp/test_read_file_tool.py
import json
from unittest.mock import AsyncMock

from libs.models.enums import ManagerRole, Surface
from libs.mcp.registry import all_tools, clear_registry
from libs.services.document_reader import DocumentFacts


def test_read_file_registers_with_caller_surfaces():
    clear_registry()
    import importlib

    import libs.mcp.tools.read_file as rf

    importlib.reload(rf)
    tool = next(t for t in all_tools() if t.name == "read_file")
    assert tool.roles == frozenset()
    assert tool.surfaces == frozenset(
        {Surface.LAB_OPERATOR, Surface.DOCTOR_OPERATOR, Surface.MANAGER_ANALYSES}
    )
    clear_registry()


async def test_read_file_run_resolves_service_from_container(make_tool_context):
    clear_registry()
    import importlib

    import libs.mcp.tools.read_file as rf

    importlib.reload(rf)
    tool = next(t for t in all_tools() if t.name == "read_file")

    svc = AsyncMock()
    svc.read.return_value = DocumentFacts(
        doc_type="analysis_form", fields={"hemoglobin": "120"}, parse_ok=True, raw="{}"
    )
    ctx = make_tool_context(role=ManagerRole.LABORATORY, surface=Surface.LAB_OPERATOR)
    ctx.container.get = AsyncMock(return_value=svc)

    result = await tool.run({"prompt": "read this form"}, ctx)
    payload = json.loads(result["content"][0]["text"])
    assert payload["doc_type"] == "analysis_form"
    assert payload["fields"]["hemoglobin"] == "120"
    assert "is_error" not in result
    clear_registry()
```

(`make_tool_context` must produce a `ToolContext` whose `.container` is an object with an `AsyncMock` `get`.)

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/libs/mcp/test_read_file_tool.py -v`
Expected: FAIL — `libs.mcp.tools.read_file` missing.

- [ ] **Step 3: Write the implementation**

`libs/mcp/tools/__init__.py`:
```python
"""Shared MCP tools used by ≥2 projects (monorepo rule). Each module
self-registers at import."""
```

`libs/mcp/tools/read_file.py`:
```python
"""The `read_file` MCP tool — the operators' hands for reading documents
(design §4 / reuse §1.4). Self-registers at import (like potential/mcp_tools.py).

Gated to the CALLER surfaces (the operators that read documents), NOT to
DOCUMENT_READER itself (that is the spawn TARGET — it does not call the tool).
In MED0 none of these surfaces ship, so the tool is registered + surface-gated
but UNREACHABLE in prod; LAB2's lab_operator is the first caller. The service is
tested directly (Task 7); the gate via the synthetic surface set (Task 5).
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

import structlog

from libs.models.enums import Surface
from libs.mcp.registry import AssistantTool, ToolContext, ToolResult, register_tool
from libs.services.document_reader import DocumentReaderService

if TYPE_CHECKING:
    pass

logger = structlog.get_logger(__name__)

_INPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "prompt": {
            "type": "string",
            "description": "What to read + which document is attached this turn.",
        }
    },
    "required": ["prompt"],
}


async def _run(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    # Resolve from the APP parent container — NEVER the closed REQUEST
    # sub-container (the MCP1 lesson; reuse §8).
    service = await ctx.container.get(DocumentReaderService)
    facts = await service.read(telegram_id=ctx.telegram_id, prompt=str(args.get("prompt", "")))
    return {
        "content": [
            {
                "type": "text",
                "text": json.dumps(
                    {"doc_type": facts.doc_type, "fields": facts.fields, "parse_ok": facts.parse_ok},
                    ensure_ascii=False,
                ),
            }
        ]
    }


register_tool(
    AssistantTool(
        name="read_file",
        description="Read an attached document (passport / analysis form / receipt / conclusion) and return structured facts.",
        input_schema=_INPUT_SCHEMA,
        roles=frozenset(),  # not role-gated — surface-gated only
        run=_run,
        surfaces=frozenset(
            {Surface.LAB_OPERATOR, Surface.DOCTOR_OPERATOR, Surface.MANAGER_ANALYSES}
        ),
    )
)
```

- [ ] **Step 4: Run, verify it passes**

Run: `pytest tests/libs/mcp/test_read_file_tool.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/mcp/tools/ tests/libs/mcp/test_read_file_tool.py
git commit -m "feat(libs/mcp): read_file tool — shared vision adapter, surface-gated (MED0 D3)"
```

---

## Task 9: Role-scoped advisor history (`HistoryScope`)

**Files:**
- Modify: `potential/services/advisor_context.py` (add `HistoryScope` + `_SCOPE_EVENTS` + per-scope state;
  `build_advisor_context` gains `scope`)
- Test: `tests/potential/services/test_advisor_context.py` (extend)

**Interfaces:**
- Consumes: existing `EventType`, `_render_event`, `_render_current_state`, `_current_cycle`.
- Produces: `HistoryScope(StrEnum)` = `MANAGER|DOCTOR|LAB`; `build_advisor_context(*, contact_id,
  telegram_id, scope: HistoryScope = HistoryScope.MANAGER) -> str`. `MANAGER` output byte-identical to today.

- [ ] **Step 1: Write the failing test**

```python
# tests/potential/services/test_advisor_context.py — append
# (Mirror this module's existing fixtures: a CardFetcher returning a
#  PotentialCardData with a crafted .events list. Reuse make_event / make_card
#  helpers already present here.)
from potential.models.enums import EventType
from potential.services.advisor_context import HistoryScope


async def test_manager_scope_byte_identical_to_default(builder, sample_card):
    default = await builder.build_advisor_context(contact_id=1, telegram_id=9)
    manager = await builder.build_advisor_context(
        contact_id=1, telegram_id=9, scope=HistoryScope.MANAGER
    )
    assert manager == default


async def test_lab_scope_keeps_only_uploads(builder_for, make_event):
    events = [
        make_event(EventType.ADDED_TO_PIPELINE),
        make_event(EventType.ANALYSIS_SUBMITTED),
        make_event(EventType.CONTACT_REJECTED),   # a doctor decision — must NOT leak
        make_event(EventType.CONTACT_REASSIGNED),  # onward routing — must NOT leak
    ]
    builder = builder_for(events)
    out = await builder.build_advisor_context(contact_id=1, telegram_id=9, scope=HistoryScope.LAB)
    assert "analysis submitted" in out
    assert "transferred to manager" not in out
    assert "added to pipeline" not in out


async def test_doctor_scope_keeps_medical_drops_routing(builder_for, make_event):
    events = [
        make_event(EventType.ANALYSIS_RESULT),
        make_event(EventType.CONTACT_REJECTED),
        make_event(EventType.CONTACT_REASSIGNED),  # manager internal — drop
        make_event(EventType.ADDED_TO_PIPELINE),    # manager internal — drop
    ]
    builder = builder_for(events)
    out = await builder.build_advisor_context(contact_id=1, telegram_id=9, scope=HistoryScope.DOCTOR)
    assert "transferred to manager" not in out
    assert "added to pipeline" not in out
```

(If `builder_for(events)` / `make_event` / `sample_card` are not already present, add small factory helpers
to this test module / its conftest that build a `PotentialCardData` with the given event list — reuse the
existing card factory the module already uses for `_render_current_state` tests.)

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/potential/services/test_advisor_context.py -k scope -v`
Expected: FAIL — `HistoryScope` undefined / `build_advisor_context` rejects `scope`.

- [ ] **Step 3: Edit `potential/services/advisor_context.py`**

3a. Add the enum + per-scope allow-lists near the top (after imports):
```python
from enum import StrEnum


class HistoryScope(StrEnum):
    """Whose slice of the SAME source (candidate_events, current cycle). The
    reader (document_reader) gets NO history and never calls the builder."""

    MANAGER = "manager"  # everything — today's behaviour (default → zero change)
    DOCTOR = "doctor"    # medical only: analyses values/verdicts/treatment/his Q&A
    LAB = "lab"          # ONLY its own uploads + its Q&A; NEVER routing / doctor decisions


# Per-scope event-type allow-lists (design §6). None = MANAGER = no filter.
# Conduit events (analyses_collected / sent_to_doctor / awaiting_more / Q&A) join
# the right set as their surfaces ship (LAB2 / MED-DOC).
_DOCTOR_EVENTS: frozenset[EventType] = frozenset(
    {
        EventType.ANALYSIS_SUBMITTED,
        EventType.ANALYSIS_RESULT,
        EventType.ANALYSIS_DONOR_RESULT,
        EventType.CONTACT_REJECTED,
    }
)
_LAB_EVENTS: frozenset[EventType] = frozenset({EventType.ANALYSIS_SUBMITTED})
_SCOPE_EVENTS: dict[HistoryScope, frozenset[EventType]] = {
    HistoryScope.DOCTOR: _DOCTOR_EVENTS,
    HistoryScope.LAB: _LAB_EVENTS,
}
```

3b. Add a scope-aware state renderer below `_render_current_state` (MANAGER routes to the existing function
verbatim so its output stays byte-identical):
```python
def _render_state_for_scope(card: PotentialCardData, scope: HistoryScope) -> str:
    if scope is HistoryScope.MANAGER:
        return _render_current_state(card)  # byte-identical to today
    parts: list[str] = []
    an = card.analyses
    an_detail = ""
    if an.kind == TrackBStageKind.ACTIVE and an.appointment_date:
        an_detail = f" (appointment {an.appointment_date})"
    elif an.submitted_at:
        an_detail = f" (submitted {an.submitted_at})"
    parts.append(_stage("analyses", an.kind, an_detail))
    if scope is HistoryScope.DOCTOR:
        # medical: + doctor verdicts + treatment, NO period/coke/money/DIF-flight
        parts.append(_stage("doctor 1st", card.doctor_1st.kind))
        tr = card.treatment
        if tr.kind == TrackBStageKind.ACTIVE and tr.treatment_end_date:
            parts.append(f"treatment: active until {tr.treatment_end_date}")
        else:
            parts.append(_stage("treatment", tr.kind))
        parts.append(_stage("doctor 2nd", card.doctor_2nd.kind))
    return "; ".join(parts)
```

3c. Thread `scope` through `build_advisor_context`:
```python
    async def build_advisor_context(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        scope: HistoryScope = HistoryScope.MANAGER,
    ) -> str:
        card = await self._card_fetcher.fetch_card(
            contact_id=contact_id, telegram_id=telegram_id
        )
        events = _current_cycle(card.events)
        allowed = _SCOPE_EVENTS.get(scope)
        if allowed is not None:
            events = [ev for ev in events if ev.event_type in allowed]
        history = "\n".join(_render_event(ev) for ev in events) or "(no events)"
        state = _render_state_for_scope(card, scope)
        return f"HISTORY:\n{history}\nCURRENT STATE:\n{state}"
```

- [ ] **Step 4: Run, verify it passes**

Run: `pytest tests/potential/services/test_advisor_context.py -v`
Expected: PASS — existing tests (MANAGER default) unchanged, new scope tests green.

- [ ] **Step 5: Commit**

```bash
git add potential/services/advisor_context.py tests/potential/services/test_advisor_context.py
git commit -m "feat(potential/advisor): role-scoped history (MANAGER default unchanged) (MED0 D5)"
```

---

## Task 10: `lab_id` migration + `Manager.lab_id` + `LAB_REGISTRY` + resolver

**Files:**
- Create: `db/migrations/call_bot/017_managers_lab_id.sql`, `libs/lab_registry.py`
- Modify: `libs/models/manager.py` (add `lab_id`)
- Test: `tests/libs/models/test_manager.py` (extend), `tests/libs/test_lab_registry.py`,
  `tests/call_bot/repositories/test_migration_017.py`

**Interfaces:**
- Consumes: `ManagerRole.LABORATORY` (Task 3), `Manager` model.
- Produces: `Manager.lab_id: int | None = None`; `LabConfig` frozen dataclass; `LAB_REGISTRY: dict[int,
  LabConfig]`; `lab_surface_allowed(manager: Manager, lab_id: int) -> bool` (owner bypasses; else
  `role == LABORATORY and manager.lab_id == lab_id`).

- [ ] **Step 1: Write the failing tests**

```python
# tests/libs/models/test_manager.py — append
from datetime import datetime

from libs.models.enums import ManagerRole
from libs.models.manager import Manager


def _mk(**kw):
    base = dict(
        id=1, telegram_id=10, pseudonym="X", role=ManagerRole.LABORATORY,
        is_active=True, created_at=datetime(2026, 1, 1),
    )
    base.update(kw)
    return Manager.model_validate(base)


def test_manager_lab_id_defaults_none():
    assert _mk().lab_id is None


def test_manager_round_trips_lab_id():
    assert _mk(lab_id=42).lab_id == 42
```

```python
# tests/libs/test_lab_registry.py
from datetime import datetime

from libs.lab_registry import LabConfig, lab_surface_allowed
from libs.models.enums import ManagerRole
from libs.models.manager import Manager


def _mgr(role, lab_id=None):
    return Manager.model_validate(
        dict(id=1, telegram_id=10, pseudonym="X", role=role, is_active=True,
             lab_id=lab_id, created_at=datetime(2026, 1, 1))
    )


def test_lab_config_shape():
    cfg = LabConfig(lab_id=1, name="Lab One", group_id=-100123, board_topic_id=2, panel="default")
    assert cfg.lab_id == 1 and cfg.group_id == -100123


def test_bound_lab_operator_allowed_for_its_lab():
    assert lab_surface_allowed(_mgr(ManagerRole.LABORATORY, lab_id=1), lab_id=1) is True


def test_lab_operator_denied_for_other_lab():
    assert lab_surface_allowed(_mgr(ManagerRole.LABORATORY, lab_id=1), lab_id=2) is False


def test_manager_role_denied_lab_surface():
    assert lab_surface_allowed(_mgr(ManagerRole.MANAGER), lab_id=1) is False


def test_owner_bypasses():
    assert lab_surface_allowed(_mgr(ManagerRole.OWNER), lab_id=1) is True
```

```python
# tests/call_bot/repositories/test_migration_017.py
# Mirror tests/call_bot/repositories/test_migration_013.py: use the same pool
# fixture + run_migrations, then assert the column exists & is nullable.
import pytest

pytestmark = pytest.mark.xdist_group("call_bot_db")


async def test_lab_id_column_present_and_nullable(pg_pool):  # reuse the conftest pool fixture name
    row = await pg_pool.fetchrow(
        """
        SELECT data_type, is_nullable
        FROM information_schema.columns
        WHERE table_schema = 'call_bot' AND table_name = 'managers' AND column_name = 'lab_id'
        """
    )
    assert row is not None
    assert row["data_type"] == "bigint"
    assert row["is_nullable"] == "YES"
```

(Use the exact pool fixture name from `tests/call_bot/repositories/conftest.py` — read it and substitute.)

- [ ] **Step 2: Run, verify they fail**

Run: `pytest tests/libs/models/test_manager.py tests/libs/test_lab_registry.py tests/call_bot/repositories/test_migration_017.py -v`
Expected: FAIL — `lab_id` unknown field / `libs.lab_registry` missing / column absent.

- [ ] **Step 3: Implement**

3a. Migration `db/migrations/call_bot/017_managers_lab_id.sql`:
```sql
-- Lab scoping (design §8): bind a `laboratory` operator to ONE lab. Nullable add
-- → backwards-read compatible (database.md #19); staff columns stay NULL for him.
-- Multi-lab ready: a 2nd lab = a config row (libs/lab_registry) + a manager row.
ALTER TABLE call_bot.managers ADD COLUMN IF NOT EXISTS lab_id bigint;

CREATE INDEX IF NOT EXISTS idx_managers_lab_id
    ON call_bot.managers (lab_id)
    WHERE lab_id IS NOT NULL;
```

3b. `libs/models/manager.py` — add the field (after `role`/`is_active` block, before `created_at`):
```python
    role: ManagerRole
    is_active: bool
    # Lab scoping (design §8): the lab this `laboratory` operator is bound to.
    # NULL for every non-lab manager. Multi-lab ready (key into LAB_REGISTRY).
    lab_id: int | None = None
    created_at: datetime
```

3c. `libs/lab_registry.py`:
```python
"""Lab registry = CONFIG, not a table (design §0.1/§8). Adding a lab = a config
row here + a `laboratory`+`lab_id` manager row — no migration. MED0 ships the
shape + resolver; no real lab is bound (LAB1 prerequisite)."""

from __future__ import annotations

from dataclasses import dataclass

from libs.models.enums import ManagerRole
from libs.models.manager import Manager


@dataclass(frozen=True, slots=True)
class LabConfig:
    lab_id: int
    name: str
    group_id: int          # forum supergroup id
    board_topic_id: int    # permanent dedicated board topic
    panel: str             # which analysis panel this lab runs


# Empty in MED0 — a real lab is added at LAB1 with the manual group bootstrap.
LAB_REGISTRY: dict[int, LabConfig] = {}


def lab_surface_allowed(manager: Manager, lab_id: int) -> bool:
    """Scoping resolver for the lab group surface (design §8). Owner bypasses;
    otherwise the manager must be a `laboratory` operator bound to THIS lab."""
    if manager.role is ManagerRole.OWNER:
        return True
    return manager.role is ManagerRole.LABORATORY and manager.lab_id == lab_id
```

- [ ] **Step 4: Run, verify they pass**

Run: `pytest tests/libs/models/test_manager.py tests/libs/test_lab_registry.py tests/call_bot/repositories/test_migration_017.py tests/libs/models/test_manager_hypothesis.py -v`
Expected: PASS (the DB test applies migration 017 idempotently via `run_migrations`).

- [ ] **Step 5: Commit**

```bash
git add db/migrations/call_bot/017_managers_lab_id.sql libs/models/manager.py libs/lab_registry.py tests/libs/models/test_manager.py tests/libs/test_lab_registry.py tests/call_bot/repositories/test_migration_017.py
git commit -m "feat(libs/access): laboratory lab_id migration + LAB_REGISTRY + scoping resolver (MED0 D7)"
```

---

## Task 11: Mock-server parity — `deleteForumTopic` + `hideGeneralForumTopic`

**Files:**
- Modify: `tests/mock_server/chat_state.py` (add `delete_forum_topic`, `hide_general_forum_topic` + state)
- Modify: `tests/mock_server/methods/forum.py` (two handlers)
- Modify: `tests/mock_server/server.py` (route both; import both)
- Test: `tests/mock_server/tests/test_forum_delete_hide.py`

**Interfaces:**
- Produces: mock routes `deleteForumTopic` (returns True; thread removed; unknown thread →
  `make_error_response("Bad Request: message thread not found")`) and `hideGeneralForumTopic` (returns True;
  records hidden state).

- [ ] **Step 1: Write the failing test**

```python
# tests/mock_server/tests/test_forum_delete_hide.py
# Mirror the existing mock-feature tests in this dir (they boot MockTelegramBot /
# MockBot and call bot.<method>). Use the same fixture the other forum tests use.
import pytest
from aiogram.exceptions import TelegramBadRequest


async def test_delete_forum_topic_removes_thread(mock_bot):
    topic = await mock_bot.bot.create_forum_topic(chat_id=-100500, name="t")
    ok = await mock_bot.bot.delete_forum_topic(
        chat_id=-100500, message_thread_id=topic.message_thread_id
    )
    assert ok is True
    with pytest.raises(TelegramBadRequest, match="thread not found"):
        await mock_bot.bot.delete_forum_topic(
            chat_id=-100500, message_thread_id=topic.message_thread_id
        )


async def test_hide_general_forum_topic_returns_true(mock_bot):
    ok = await mock_bot.bot.hide_general_forum_topic(chat_id=-100500)
    assert ok is True
```

(Use the actual fixture name the sibling forum mock tests use — read one in `tests/mock_server/tests/`.)

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/mock_server/tests/test_forum_delete_hide.py -v`
Expected: FAIL — method not routed (mock returns method-not-found / aiogram error).

- [ ] **Step 3: Implement**

3a. `tests/mock_server/chat_state.py` — add a hidden-general set + delete:
```python
    def delete_forum_topic(self, chat_id: int, message_thread_id: int) -> bool:
        topics = self._forum_topics.get(chat_id)
        if topics is None or message_thread_id not in topics:
            return False
        del topics[message_thread_id]
        return True

    def hide_general_forum_topic(self, chat_id: int) -> bool:
        self._hidden_general.add(chat_id)
        return True
```
Initialize `self._hidden_general: set[int] = set()` next to `self._forum_topics = {}` (~line 123). In the
existing `clear`/reset path (~line 537-544) also clear `_hidden_general`.

3b. `tests/mock_server/methods/forum.py` — add handlers (mirror `handle_close_forum_topic`):
```python
def handle_delete_forum_topic(
    data: dict[str, Any], chat_state: ChatState
) -> dict[str, Any]:
    """deleteForumTopic — https://core.telegram.org/bots/api#deleteforumtopic"""
    chat_id = _safe_int(data.get("chat_id"))
    message_thread_id = _safe_int(data.get("message_thread_id"))
    if chat_id is None or message_thread_id is None:
        return make_error_response(
            "Bad Request: chat_id and message_thread_id are required"
        )
    if not chat_state.delete_forum_topic(chat_id, message_thread_id):
        return make_error_response("Bad Request: message thread not found")
    logger.debug("deleteForumTopic: chat=%d, thread=%d", chat_id, message_thread_id)
    return make_true_response()


def handle_hide_general_forum_topic(
    data: dict[str, Any], chat_state: ChatState
) -> dict[str, Any]:
    """hideGeneralForumTopic — https://core.telegram.org/bots/api#hidegeneralforumtopic"""
    chat_id = _safe_int(data.get("chat_id"))
    if chat_id is None:
        return make_error_response("Bad Request: chat_id is required")
    chat_state.hide_general_forum_topic(chat_id)
    logger.debug("hideGeneralForumTopic: chat=%d", chat_id)
    return make_true_response()
```
Update the module docstring's "Handles:" line to include both.

3c. `tests/mock_server/server.py` — import + route (near lines 21-35 / 176-179):
```python
    handle_delete_forum_topic,
    handle_hide_general_forum_topic,
```
```python
            "deleteForumTopic": lambda d: handle_delete_forum_topic(d, chat_state),
            "hideGeneralForumTopic": lambda d: handle_hide_general_forum_topic(d, chat_state),
```

- [ ] **Step 4: Run, verify it passes + run `/mock-sync`**

Run: `pytest tests/mock_server/tests/test_forum_delete_hide.py -v`
Expected: PASS. Then run the `/mock-sync` slash command and address any drift it reports.

- [ ] **Step 5: Commit**

```bash
git add tests/mock_server/chat_state.py tests/mock_server/methods/forum.py tests/mock_server/server.py tests/mock_server/tests/test_forum_delete_hide.py
git commit -m "test(mock): deleteForumTopic + hideGeneralForumTopic parity (MED0 D8)"
```

---

## Task 12: `topic_service` — lifecycle (bootstrap + create/ensure/delete/lock/rebuild)

**Files:**
- Create: `libs/services/topic_service.py`
- Test: `tests/libs/services/test_topic_service.py`

**Interfaces:**
- Consumes: aiogram `Bot`, `redis.Redis`, the mock TG server (tests).
- Produces: `TopicService(bot, redis, *, lock_ttl=10)` with:
  - `async bootstrap_board(group_id, board_name) -> int` (hide general, create board topic, return thread id)
  - `async ensure_personal_topic(group_id, key, name) -> int` (race-locked create-if-absent via Redis
    `SET … NX EX`; returns the thread id, cached in Redis under `key`)
  - `async delete_topic(group_id, thread_id) -> bool` (True deleted / already-gone; False kept-for-retry on a
    real delete failure)
  - `async rebuild_from_files(group_id, thread_id, files: list[FileRef]) -> None` (re-post by `file_id`;
    stale id → placeholder, never crash). `FileRef` = frozen `(file_id: str, kind: str, caption: str)`.

- [ ] **Step 1: Write the failing test** (isolation: fakeredis + the mock TG `Bot`)

```python
# tests/libs/services/test_topic_service.py
import pytest
from aiogram.exceptions import TelegramBadRequest
from fakeredis.aioredis import FakeRedis

from libs.services.topic_service import FileRef, TopicService

pytestmark = pytest.mark.asyncio


@pytest.fixture
async def redis_client():
    r = FakeRedis(decode_responses=True)
    yield r
    await r.aclose()


async def test_ensure_personal_topic_creates_once(redis_client, mock_bot):
    svc = TopicService(mock_bot.bot, redis_client)
    t1 = await svc.ensure_personal_topic(group_id=-100500, key="send:1", name="Karimova 25 May")
    t2 = await svc.ensure_personal_topic(group_id=-100500, key="send:1", name="Karimova 25 May")
    assert t1 == t2  # second call returns the cached thread, no duplicate create


async def test_delete_topic_handles_already_gone(redis_client, mock_bot):
    svc = TopicService(mock_bot.bot, redis_client)
    tid = await svc.ensure_personal_topic(group_id=-100500, key="send:2", name="x")
    assert await svc.delete_topic(group_id=-100500, thread_id=tid) is True
    # second delete → mock raises "thread not found" → treated as already-deleted
    assert await svc.delete_topic(group_id=-100500, thread_id=tid) is True


async def test_bootstrap_board_hides_general_and_creates_board(redis_client, mock_bot):
    svc = TopicService(mock_bot.bot, redis_client)
    board = await svc.bootstrap_board(group_id=-100500, board_name="🧪 Analyses")
    assert isinstance(board, int)


async def test_rebuild_skips_stale_file_without_crashing(redis_client, mock_bot, monkeypatch):
    svc = TopicService(mock_bot.bot, redis_client)
    tid = await svc.ensure_personal_topic(group_id=-100500, key="send:3", name="x")
    # one good, one stale: stale send_document raises, must NOT crash the rebuild
    calls = {"n": 0}
    real = mock_bot.bot.send_document

    async def flaky(*a, **k):
        calls["n"] += 1
        if calls["n"] == 1:
            raise TelegramBadRequest(method=None, message="Bad Request: wrong file identifier")
        return await real(*a, **k)

    monkeypatch.setattr(mock_bot.bot, "send_document", flaky)
    await svc.rebuild_from_files(
        group_id=-100500,
        thread_id=tid,
        files=[FileRef("stale", "document", "a"), FileRef("ok", "document", "b")],
    )
    assert calls["n"] == 2  # both attempted; stale handled
```

(Use the project's mock `Bot` fixture — `mock_bot` here mirrors the forum mock tests. If the fixture name
differs, substitute it.)

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/libs/services/test_topic_service.py -v`
Expected: FAIL — module missing.

- [ ] **Step 3: Write the implementation** (lifecycle only — sweep is Task 13)

```python
# libs/services/topic_service.py
"""Forum-topic lifecycle engine (design §3.4 / §7.1, reuse §0b). ONE generic
engine: lab now, doctor later, future groups. DB is the source of truth; the
Telegram topic is a disposable rendering rebuilt 1:1 from `file_id` on demand.

MED0 builds + isolation-tests the engine against the mock server; NO real group
is wired (LAB1). Persistence of topic state is via injected ports (the Redis
thread cache here + the `OverdueTopicSource` Protocol for the sweep, Task 13) so
the asyncpg-backed adapter lands with the lab project — no cross-project import.
"""

from __future__ import annotations

from dataclasses import dataclass

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from redis.asyncio import Redis

logger = structlog.get_logger(__name__)

# "thread not found" substrings (telegram-features error matrix) → already-deleted.
_THREAD_GONE = ("thread not found", "message thread not found", "THREAD_NOT_FOUND")


@dataclass(frozen=True, slots=True)
class FileRef:
    file_id: str
    kind: str      # "document" | "photo" | "video"
    caption: str


def _is_thread_gone(exc: TelegramBadRequest) -> bool:
    msg = (exc.message or "").lower()
    return any(s.lower() in msg for s in _THREAD_GONE)


class TopicService:
    __slots__ = ("_bot", "_redis", "_lock_ttl")

    def __init__(self, bot: Bot, redis: Redis, *, lock_ttl: int = 10) -> None:
        self._bot = bot
        self._redis = redis
        self._lock_ttl = lock_ttl

    @staticmethod
    def _thread_key(group_id: int, key: str) -> str:
        return f"topic:thread:{group_id}:{key}"

    @staticmethod
    def _lock_key(group_id: int, key: str) -> str:
        return f"topic:lock:{group_id}:{key}"

    async def bootstrap_board(self, *, group_id: int, board_name: str) -> int:
        await self._bot.hide_general_forum_topic(chat_id=group_id)
        topic = await self._bot.create_forum_topic(chat_id=group_id, name=board_name)
        logger.info("topic_created", group_id=group_id, kind="board", thread_id=topic.message_thread_id)
        return topic.message_thread_id

    async def ensure_personal_topic(self, *, group_id: int, key: str, name: str) -> int:
        cached = await self._redis.get(self._thread_key(group_id, key))
        if cached is not None:
            return int(cached)
        # Race guard (design §3.4): SET NX serializes create-vs-create/delete.
        got_lock = await self._redis.set(
            self._lock_key(group_id, key), "1", nx=True, ex=self._lock_ttl
        )
        if not got_lock:
            # someone else is creating — re-read after a tiny yield
            cached = await self._redis.get(self._thread_key(group_id, key))
            if cached is not None:
                return int(cached)
            logger.warning("topic_create_race_lost", group_id=group_id, key=key)
        topic = await self._bot.create_forum_topic(chat_id=group_id, name=name)
        await self._redis.set(self._thread_key(group_id, key), topic.message_thread_id)
        logger.info("topic_created", group_id=group_id, key=key, thread_id=topic.message_thread_id)
        return topic.message_thread_id

    async def delete_topic(self, *, group_id: int, thread_id: int) -> bool:
        """True = deleted (or already gone) + caller may clear the mark.
        False = a real delete failure (kicked / lost rights) → KEEP the mark,
        retry next sweep (design §3.4 delete-fail handling)."""
        try:
            await self._bot.delete_forum_topic(chat_id=group_id, message_thread_id=thread_id)
        except TelegramBadRequest as exc:
            if _is_thread_gone(exc):
                logger.info("topic_deleted", group_id=group_id, thread_id=thread_id, already_gone=True)
                return True
            logger.error("topic_delete_failed", group_id=group_id, thread_id=thread_id, error=exc.message)
            return False
        logger.info("topic_deleted", group_id=group_id, thread_id=thread_id, already_gone=False)
        return True

    async def rebuild_from_files(
        self, *, group_id: int, thread_id: int, files: list[FileRef]
    ) -> None:
        """Re-post each file by `file_id`. A stale id → "файл недоступен"
        placeholder + log; never crash the rebuild (design §3.4)."""
        for ref in files:
            try:
                await self._send_one(group_id, thread_id, ref)
            except TelegramBadRequest as exc:
                logger.warning(
                    "topic_restore_file_unavailable",
                    group_id=group_id,
                    thread_id=thread_id,
                    file_kind=ref.kind,
                    error=exc.message,
                )
                await self._bot.send_message(
                    chat_id=group_id,
                    message_thread_id=thread_id,
                    text="⚠️ файл недоступен / fayl mavjud emas",
                )
        logger.info("topic_restored", group_id=group_id, thread_id=thread_id, files=len(files))

    async def _send_one(self, group_id: int, thread_id: int, ref: FileRef) -> None:
        common = {"chat_id": group_id, "message_thread_id": thread_id, "caption": ref.caption}
        if ref.kind == "photo":
            await self._bot.send_photo(photo=ref.file_id, **common)
        elif ref.kind == "video":
            await self._bot.send_video(video=ref.file_id, **common)
        else:
            await self._bot.send_document(document=ref.file_id, **common)
```

If the mock server does not yet serve `send_video`/`send_photo` with `message_thread_id`, the test only
exercises `send_document`; add the other mock methods only if a test needs them (keep mock parity true).

- [ ] **Step 4: Run, verify it passes**

Run: `pytest tests/libs/services/test_topic_service.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/services/topic_service.py tests/libs/services/test_topic_service.py
git commit -m "feat(libs/topics): topic lifecycle engine — create/delete/lock/rebuild (MED0 D6)"
```

---

## Task 13: `topic_service` — sweep (Redis timer + `OverdueTopicSource` port + gating)

**Files:**
- Modify: `libs/services/topic_service.py` (add `OverdueTopicSource` Protocol + `arm_delete_timer` +
  `sweep`)
- Test: `tests/libs/services/test_topic_service.py` (extend)

**Interfaces:**
- Produces: `OverdueTopicSource(Protocol)` with `async overdue(now: datetime) -> list[OverdueTopic]`;
  frozen `OverdueTopic(group_id, thread_id, key, is_deletable: bool)` (the caller's predicate already
  applied — round closed AND no unanswered question AND 24 h since last activity);
  `TopicService.arm_delete_timer(group_id, key, *, seconds)` (Redis EX marker — fast path);
  `TopicService.sweep(source, *, now) -> int` (deletes every deletable overdue topic, clears its mark,
  keeps marks for ones whose delete failed; returns count deleted).

- [ ] **Step 1: Write the failing test**

```python
# tests/libs/services/test_topic_service.py — append
from datetime import datetime

from libs.services.topic_service import OverdueTopic


class _FakeSource:
    def __init__(self, items):
        self._items = items

    async def overdue(self, now):
        return self._items


async def test_sweep_deletes_only_deletable(redis_client, mock_bot):
    svc = TopicService(mock_bot.bot, redis_client)
    keep = await svc.ensure_personal_topic(group_id=-100500, key="send:open", name="open")
    drop = await svc.ensure_personal_topic(group_id=-100500, key="send:done", name="done")
    source = _FakeSource(
        [
            OverdueTopic(group_id=-100500, thread_id=keep, key="send:open", is_deletable=False),
            OverdueTopic(group_id=-100500, thread_id=drop, key="send:done", is_deletable=True),
        ]
    )
    deleted = await svc.sweep(source, now=datetime(2026, 6, 25, 12))
    assert deleted == 1
    # the kept (round still open) topic is untouched
    assert await redis_client.get(svc._thread_key(-100500, "send:open")) is not None
    # the deleted topic's thread cache is cleared
    assert await redis_client.get(svc._thread_key(-100500, "send:done")) is None
```

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/libs/services/test_topic_service.py -k sweep -v`
Expected: FAIL — `OverdueTopic` / `sweep` undefined.

- [ ] **Step 3: Implement** (append to `libs/services/topic_service.py`)

```python
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True, slots=True)
class OverdueTopic:
    group_id: int
    thread_id: int
    key: str
    is_deletable: bool  # caller already applied round-open / unanswered-question / 24h gating


class OverdueTopicSource(Protocol):
    """The DB-fallback sweep source (design §3.4). LAB1 supplies the asyncpg
    adapter; MED0 tests with an in-memory fake. DB is the truth, Redis only
    accelerates."""

    async def overdue(self, now: datetime) -> list[OverdueTopic]: ...
```

Add the two methods to `TopicService` (and `_lock_ttl` already in slots; no new slots needed):
```python
    async def arm_delete_timer(self, *, group_id: int, key: str, seconds: int) -> None:
        """Redis fast-path marker (design §3.4). The sweep is the DB-fallback +
        startup safety net, so a lost Redis key never litters the group."""
        await self._redis.set(f"topic:dueat:{group_id}:{key}", "1", ex=seconds)

    async def sweep(self, source: OverdueTopicSource, *, now: datetime) -> int:
        """Delete every overdue + deletable topic; clear its thread cache. A
        non-deletable topic (round open / unanswered question) is skipped. A
        topic whose delete FAILED keeps its mark for the next sweep."""
        deleted = 0
        for item in await source.overdue(now):
            if not item.is_deletable:
                continue
            ok = await self.delete_topic(group_id=item.group_id, thread_id=item.thread_id)
            if ok:
                await self._redis.delete(self._thread_key(item.group_id, item.key))
                deleted += 1
        logger.info("topic_sweep_run", deleted=deleted, now=now.isoformat())
        return deleted
```

- [ ] **Step 4: Run, verify it passes**

Run: `pytest tests/libs/services/test_topic_service.py -v`
Expected: PASS (lifecycle + sweep).

- [ ] **Step 5: Commit**

```bash
git add libs/services/topic_service.py tests/libs/services/test_topic_service.py
git commit -m "feat(libs/topics): sweep + OverdueTopicSource port + delete timer (MED0 D6)"
```

---

## Task 14: `TopicGroupGuard` middleware + bilingual texts

**Files:**
- Create: `libs/middleware/feature/topic_group_guard.py`, `libs/templates/topic_group.py`
- Test: `tests/libs/middleware/test_topic_group_guard.py`

**Interfaces:**
- Consumes: aiogram `BaseMiddleware`, `_t`, `schedule_delete` (`libs/common/schedule_delete.py`).
- Produces: `TopicGroupGuard(is_allowed: Callable[[int, int], Awaitable[bool]], *, board_topic_id: int)` —
  an outer middleware: a denied button → toast `no_access` + stop + `group_access_denied` log; a non-allowed
  text in the board topic → delete + self-deleting hint (`use_buttons` if allowed-but-text, `no_access`
  otherwise) + stop; an allowed button → pass to handler.
- `TopicGroupTemplates.no_access()` / `.use_buttons()` (bilingual).

- [ ] **Step 1: Write the failing test**

```python
# tests/libs/middleware/test_topic_group_guard.py
from unittest.mock import AsyncMock

import pytest
from aiogram.types import CallbackQuery, Message

from libs.middleware.feature.topic_group_guard import TopicGroupGuard

pytestmark = pytest.mark.asyncio


def _allow(result: bool):
    async def _is_allowed(chat_id: int, user_id: int) -> bool:
        return result

    return _is_allowed


async def test_denied_button_toasts_and_stops():
    guard = TopicGroupGuard(_allow(False), board_topic_id=2)
    cb = AsyncMock(spec=CallbackQuery)
    cb.message = AsyncMock()
    cb.message.chat.id = -100500
    cb.from_user.id = 77
    handler = AsyncMock()
    await guard(handler, cb, {})
    cb.answer.assert_awaited_once()
    handler.assert_not_called()  # stopped


async def test_allowed_button_passes_through():
    guard = TopicGroupGuard(_allow(True), board_topic_id=2)
    cb = AsyncMock(spec=CallbackQuery)
    cb.message = AsyncMock()
    cb.message.chat.id = -100500
    cb.from_user.id = 77
    handler = AsyncMock(return_value="ok")
    result = await guard(handler, cb, {})
    assert result == "ok"


async def test_text_in_board_topic_deleted_for_outsider():
    guard = TopicGroupGuard(_allow(False), board_topic_id=2)
    msg = AsyncMock(spec=Message)
    msg.chat.id = -100500
    msg.message_thread_id = 2  # the board topic
    msg.from_user.id = 77
    msg.text = "junk"
    handler = AsyncMock()
    await guard(handler, msg, {})
    msg.delete.assert_awaited()  # junk removed
    handler.assert_not_called()
```

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/libs/middleware/test_topic_group_guard.py -v`
Expected: FAIL — module missing.

- [ ] **Step 3: Implement**

`libs/templates/topic_group.py`:
```python
"""Bilingual texts for `TopicGroupGuard` (design §3.12). RU/UZ pairs are the
canonical source; the lab surface is UZ."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class TopicGroupTemplates:
    @staticmethod
    def no_access() -> str:
        return _t(ru="🔴 У вас нет доступа", uz="🔴 Sizda ruxsat yo'q")

    @staticmethod
    def use_buttons() -> str:
        return _t(ru="Пользуйтесь кнопками 👇", uz="Tugmalardan foydalaning 👇")
```

`libs/middleware/feature/topic_group_guard.py`:
```python
"""Generic group-surface guard (design §3.12 / §7.2). A fusion of
ManagerAccessMiddleware (toast-on-deny + access log) and ContentFilterMiddleware
(delete junk + self-deleting hint) — but for a forum group, not DM/FSM. The
board is deliberately NOT a Telegram-closed topic (a closed topic can't exempt
the answering employee) — NEVER "improve" it to a closed topic.

Constructed by the feature with `is_allowed(chat_id, user_id)` + board topic id.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from libs.common.schedule_delete import schedule_delete
from libs.templates.topic_group import TopicGroupTemplates

logger = structlog.get_logger(__name__)


class TopicGroupGuard(BaseMiddleware):
    __slots__ = ("_is_allowed", "_board_topic_id")

    def __init__(
        self,
        is_allowed: Callable[[int, int], Awaitable[bool]],
        *,
        board_topic_id: int,
    ) -> None:
        self._is_allowed = is_allowed
        self._board_topic_id = board_topic_id
        super().__init__()

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if isinstance(event, CallbackQuery):
            return await self._on_button(handler, event, data)
        if isinstance(event, Message):
            return await self._on_message(handler, event, data)
        return await handler(event, data)

    async def _on_button(self, handler, cb: CallbackQuery, data) -> Any:
        chat_id = cb.message.chat.id if cb.message else 0
        user_id = cb.from_user.id
        if await self._is_allowed(chat_id, user_id):
            return await handler(cb, data)
        await cb.answer(TopicGroupTemplates.no_access(), show_alert=False)
        logger.info("group_access_denied", chat_id=chat_id, user_id=user_id, surface="group")
        return None

    async def _on_message(self, handler, msg: Message, data) -> Any:
        chat_id = msg.chat.id
        user_id = msg.from_user.id if msg.from_user else 0
        allowed = await self._is_allowed(chat_id, user_id)
        # Board topic is bot-cards only → delete every text. (Personal-topic
        # content is agent-classified elsewhere — not this guard's job.)
        if msg.message_thread_id == self._board_topic_id:
            hint = (
                TopicGroupTemplates.use_buttons()
                if allowed
                else TopicGroupTemplates.no_access()
            )
            await self._delete_with_hint(msg, hint)
            logger.info("group_text_deleted", chat_id=chat_id, user_id=user_id, allowed=allowed)
            return None
        if not allowed:
            await self._delete_with_hint(msg, TopicGroupTemplates.no_access())
            logger.info("group_text_deleted", chat_id=chat_id, user_id=user_id, allowed=False)
            return None
        return await handler(msg, data)

    async def _delete_with_hint(self, msg: Message, hint: str) -> None:
        # delete the offending message + a self-deleting hint (3 s, like the
        # content filter). schedule_delete is fire-and-forget + error-suppressed.
        await msg.delete()
        reply = await msg.answer(hint)
        schedule_delete(msg.bot, msg.chat.id, [reply.message_id])
```

(Confirm `schedule_delete`'s exact signature in `libs/common/schedule_delete.py` and match it; if it takes
`ids: list[int]` + `delay` it matches the call above.)

- [ ] **Step 4: Run, verify it passes**

Run: `pytest tests/libs/middleware/test_topic_group_guard.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/middleware/feature/topic_group_guard.py libs/templates/topic_group.py tests/libs/middleware/test_topic_group_guard.py
git commit -m "feat(libs/middleware): TopicGroupGuard generic group-surface guard (MED0 D6)"
```

---

## Task 15: Providers wiring — pools + DOCUMENT_READER manager + DocumentReaderService + setup script

**Files:**
- Modify: `libs/config.py` (add `document_reader_project_path`)
- Create: `libs/providers/claude_pools.py`, `scripts/setup_surface.sh`
- Modify: `libs/providers/__init__.py` (register the new provider(s))
- Test: `tests/libs/providers/test_claude_pools.py`

**Interfaces:**
- Consumes: `DEFAULT_POOL`, `ClaudePool` (Task 1); `Surface`, `build_document_reader_config`,
  `register_surface` (Task 6); `ClaudeProcessManager` (Task 2); `DocumentReaderService` (Task 7); `Settings`.
- Produces: a Dishka provider exposing two `ClaudePool`s (default → `DEFAULT_POOL`, lab → new
  `Semaphore(2)`), the DOCUMENT_READER `ClaudeProcessManager` (lab pool, memory-less, cwd from Settings), and
  the APP-scope `DocumentReaderService`. `scripts/setup_surface.sh <surface>` builds the bundle.

- [ ] **Step 1: Write the failing test**

```python
# tests/libs/providers/test_claude_pools.py
import asyncio

import pytest
from dishka import make_async_container

from libs.config import Settings
from libs.providers.claude_pools import ClaudePoolProvider, DocumentReaderProvider
from libs.services.claude_pool import DEFAULT_POOL, ClaudePool
from libs.services.document_reader import DocumentReaderService

pytestmark = pytest.mark.asyncio


@pytest.fixture
def settings(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", "x")
    monkeypatch.setenv("DATABASE_URL", "postgresql://x/x")
    monkeypatch.setenv("DOCUMENT_READER_PROJECT_PATH", "/srv/document-reader")
    return Settings()  # type: ignore[call-arg]


async def test_default_pool_is_the_shared_singleton(settings):
    container = make_async_container(ClaudePoolProvider(), context={Settings: settings})
    # the DI ClaudePool must BE the module DEFAULT_POOL (shared semaphore) so
    # everything resolved on the default pool shares the cap with direct callers.
    pool = await container.get(ClaudePool)
    assert pool is DEFAULT_POOL
    await container.close()


async def test_document_reader_service_resolves_on_lab_pool(settings):
    container = make_async_container(
        ClaudePoolProvider(), DocumentReaderProvider(), context={Settings: settings}
    )
    svc = await container.get(DocumentReaderService)
    assert isinstance(svc, DocumentReaderService)
    await container.close()
```

> **Provider note (decided):** Dishka cannot key two values of the SAME type (`ClaudePool`) without extra
> machinery, so MED0 takes the simplest path: the **lab pool is internal to `DocumentReaderProvider`** (built
> there, handed straight to the DOCUMENT_READER manager) and is NOT a standalone injectable; only
> `DEFAULT_POOL` is exposed as an injectable `ClaudePool`. If a later phase needs the lab pool injected on its
> own, introduce a thin `LabPool(ClaudePool)` subclass then (its own DI key) — not now (YAGNI).

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/libs/providers/test_claude_pools.py -v`
Expected: FAIL — provider module / settings field missing.

- [ ] **Step 3: Implement**

3a. `libs/config.py` — add after `potential_normalizer_project_path`:
```python
    # Document-reader surface — Claude Code project path (read_file bundle).
    document_reader_project_path: str = ""
```

3b. `libs/providers/claude_pools.py` (option (b) — lab pool internal to the reader manager):
```python
"""DI for per-pool Claude concurrency + the shared document-reader (design §2/§3/§4).

The `default` pool IS the module-level DEFAULT_POOL so every direct
ClaudeProcessManager construction shares one cap (behaviour-identical). The lab
pool is a distinct Semaphore(2) handed to the DOCUMENT_READER manager so bulk
reads never starve the manager normalizer.
"""

from __future__ import annotations

import asyncio

from dishka import Provider, Scope, provide

from libs.config import Settings
from libs.services.claude_pool import DEFAULT_CONCURRENCY, DEFAULT_POOL, ClaudePool
from libs.services.claude_process_manager import ClaudeProcessManager
from libs.services.document_reader import DocumentReaderService
from libs.services.normalizer_surface import (
    build_document_reader_config,
    register_surface,
)


class ClaudePoolProvider(Provider):
    scope = Scope.APP

    @provide
    def default_pool(self) -> ClaudePool:
        # The shared default cap — same object every direct caller already uses.
        return DEFAULT_POOL


class DocumentReaderProvider(Provider):
    scope = Scope.APP

    @provide
    def document_reader_service(self, settings: Settings) -> DocumentReaderService:
        lab_pool = ClaudePool("lab", asyncio.Semaphore(DEFAULT_CONCURRENCY))
        cfg = build_document_reader_config(
            bundle_dir=settings.document_reader_project_path, lab_pool=lab_pool
        )
        # Register the surface row (idempotent guard: only once) so SURFACES is
        # exercised; MED0 ships exactly this one live row.
        from libs.services.normalizer_surface import SURFACES, Surface

        if Surface.DOCUMENT_READER not in SURFACES:
            register_surface(cfg)
        reader = ClaudeProcessManager(
            cwd=cfg.bundle_dir,
            tools=cfg.tools,
            session_store=None,  # memory-less one-shot (cfg.memory is False)
            pool=cfg.pool,
        )
        return DocumentReaderService(reader)
```

(Make the test from Step 1 match option (b): drop the `component="default"` lookup; assert
`await container.get(ClaudePool) is DEFAULT_POOL` and that `DocumentReaderService` resolves.)

3c. `libs/providers/__init__.py` — add both to `get_libs_providers()`:
```python
    from libs.providers.claude_pools import ClaudePoolProvider, DocumentReaderProvider

    return [InfraProvider(), AdIntakeProvider(), ClaudePoolProvider(), DocumentReaderProvider()]
```

3d. `scripts/setup_surface.sh` (generic clone of `setup_potential_normalizer.sh`):
```bash
#!/usr/bin/env bash
set -euo pipefail

# Generic per-surface brain-bundle builder (design §3). Usage: setup_surface.sh <surface>
# MED0 wires only `document_reader` (cwd = the universal vision reader brain).
SURFACE="${1:?usage: setup_surface.sh <surface>}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

case "$SURFACE" in
  document_reader)
    DIR="$PROJECT_ROOT/document-reader"
    BRAIN="docs/libs/vision/document-reader.md"
    ;;
  *)
    echo "unknown surface: $SURFACE" >&2; exit 1 ;;
esac

echo "Setting up surface bundle: $SURFACE -> $DIR"
mkdir -p "$DIR/.claude/rules"
[ -d "$DIR/.git" ] || git init "$DIR" --quiet
rm -rf "$DIR/.claude/rules"
mkdir -p "$DIR/.claude/rules"
cp "$PROJECT_ROOT/$BRAIN" "$DIR/CLAUDE.md"

# DOCUMENT_READER needs the SDK built-in vision (file read) — allow it; deny edits.
cat > "$DIR/.claude/settings.json" << 'SETTINGS'
{
  "permissions": {
    "deny": ["Edit", "Write", "Bash", "NotebookEdit"]
  }
}
SETTINGS

echo "Done. $SURFACE bundle at $DIR"
```
Make it executable: `chmod +x scripts/setup_surface.sh`. Hook it into the deploy build the same way
`setup_potential_normalizer.sh` is (note the deploy wiring in the system doc; MED0 does NOT change deploy
config files — flag it for the deploy step / LAB2 when the path goes live).

- [ ] **Step 4: Run, verify it passes**

Run: `pytest tests/libs/providers/test_claude_pools.py -v`
Expected: PASS. Then run the broad suite to confirm DI assembly is intact:
`pytest tests/libs/ tests/potential/ tests/call_bot/ -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/config.py libs/providers/claude_pools.py libs/providers/__init__.py scripts/setup_surface.sh tests/libs/providers/test_claude_pools.py
git commit -m "feat(libs/providers): ClaudePool + DocumentReader DI + setup_surface.sh (MED0 D1/D2/D3)"
```

---

## Task 16 (FINAL): System docs by-topic + logging-events registry

**Files:**
- Create: `docs/libs/claude/pool.md`, `docs/libs/claude/surfaces.md`, `docs/libs/vision/read-file-service.md`,
  `docs/libs/mcp/surface-gate.md`, `docs/libs/topics/topic-service.md`, `docs/libs/topics/group-guard.md`,
  `docs/libs/access/laboratory-role.md`, `docs/potential/system/normalizer/history-scoping.md`
- Modify: the relevant `docs/<project>/logging-events.md` registries (register the new events)
- Test: existing logging drift-lock test (no new test file; the events registry drift-lock must pass)

**NO manager spec. NO `SKILL_PROJECTS` change.** (design §9 — MED0 has no manager surface.)

- [ ] **Step 1: Write the eight system docs** — English, technical, by topic. Each documents the shipped
  unit: file path, public API/signature, invariants, branches, and the acceptance it satisfies. Content
  outline per file:
  - `docs/libs/claude/pool.md` — `ClaudePool` + `DEFAULT_POOL`; why per-instance not global; the engine swap;
    `default`(=2) vs `lab`(=2); how a surface picks its pool.
  - `docs/libs/claude/surfaces.md` — `Surface` enum + `SurfaceConfig` + `SURFACES` registry; surface = data;
    MED0 ships only DOCUMENT_READER live; existing subclasses untouched (decision §0.4); `setup_surface.sh`.
  - `docs/libs/vision/read-file-service.md` — `DocumentReaderService` + defensive parse contract
    (fenced/malformed/empty → `unreadable`, never crash); `remember=False` one-shot; liveness boundary (no
    prod caller until LAB2); the `read_file` MCP tool + its caller surfaces.
  - `docs/libs/mcp/surface-gate.md` — the two-axis predicate `_tool_visible`; role path unchanged; double
    lock; boundary discipline (Surface in libs.models).
  - `docs/libs/topics/topic-service.md` — lifecycle (bootstrap/ensure/delete/rebuild), race lock, sweep +
    `OverdueTopicSource` port (DB adapter is LAB1), delete-fail handling, rebuild-by-`file_id`; every event.
  - `docs/libs/topics/group-guard.md` — `TopicGroupGuard` fusion; the board-is-not-closed rule; deny/delete
    matrix; bilingual texts location.
  - `docs/libs/access/laboratory-role.md` — `ManagerRole.LABORATORY` + `managers.lab_id` migration 017 +
    `LAB_REGISTRY` config + `lab_surface_allowed` resolver; backwards-read compat; multi-lab readiness.
  - `docs/potential/system/normalizer/history-scoping.md` — `HistoryScope` + per-scope allow-lists + state
    slices; MANAGER byte-identical default; LAB/DOCTOR consumed at LAB2/MED-DOC.

- [ ] **Step 2: Register the new structlog events** in the relevant `logging-events.md` registry/registries
  (design §10): `document_read_started`, `document_read_completed`, `document_read_parse_failed`,
  `topic_created`, `topic_deleted`, `topic_restored`, `topic_sweep_run`, `topic_delete_failed`,
  `topic_create_race_lost`, `topic_restore_file_unavailable`, `group_access_denied`, `group_text_deleted`;
  and note the `pool` field added to `claude_process_started`. (The `module` tag for `libs/` events follows
  the existing `_add_module` mapping — confirm `claude`/`libs` map correctly; if a `libs`-origin module tag
  is missing, this is the place it surfaces.)

- [ ] **Step 3: Run the logging + docs drift-locks**

Run: `pytest tests/libs/logging/ tests/libs/docs/ -q`
Expected: PASS — no Cyrillic-outside-tables regression (MED0 added no manager skill), events registry in
sync. (If a logging-events drift-lock enumerates flow `*_started`/`*_completed` pairs and flags the new
`document_read_*`, ensure both `started` and `completed` exist — they do.)

- [ ] **Step 4: Full suite**

Run: `pytest tests/ -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add docs/libs/ docs/potential/system/normalizer/history-scoping.md docs/*/logging-events.md
git commit -m "docs(medtrack/MED0): system docs by-topic + logging-events (no manager spec) (MED0)"
```

---

## Spec re-review (Plan step requirement) — "what did we miss?"

The development-plan Plan rule mandates re-reviewing the drafted specs. MED0 ships NO manager behaviour, so
there is no manager-spec "every outcome" surface to re-cover. The technical acceptance (design §12) is the
checklist; every item maps to a task:

| Acceptance (design §12) | Covered by |
|---|---|
| 1. Pools — concurrent to cap / same-pool serialize | Task 1 (barrier tests) + Task 2 (engine wiring) |
| 2. read_file returns facts; parser survives fenced/malformed/empty | Task 7 |
| 3. Surface gate visible iff surface; role unchanged; double-lock denies forged | Task 5 |
| 4. History scopes — MANAGER byte-identical; LAB/DOCTOR drop forbidden lines | Task 9 |
| 5. Topics — create → delete-after-gated → rebuild-by-file_id; sweep; race; delete-fail keeps mark | Tasks 11+12+13 |
| 6. Guard — blocks managers (toast + junk delete), passes laboratory | Task 14 |
| 7. Role/migration — applies idempotently; resolver allows bound lab, denies others; round-trips lab_id | Task 10 |

Gaps deliberately deferred (design §0.4/§0.5/§3/§7.1): live normalizer NOT migrated onto the registry; no
real lab group/operator bound; the DB-backed `OverdueTopicSource` adapter + the live sweep job registration
land at LAB1; the `read_file` prod caller lands at LAB2. None ship behaviour in MED0.

---

## Post-work + acceptance (after Execute, fresh sessions)

1. **Post-work** (CLEAN session, strict order, per `.claude/rules/development-plan.md`):
   `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` (subagents REQUIRED here, the only
   step they're allowed) → `/commit`.
2. **Technical acceptance** (design §12, reuse §0d — MED0 is libs/infra → TECHNICAL, not document-driven):
   in a fresh session run the 7 acceptance checks above end-to-end; owner repeats the mechanical bits by hand.
3. **Phase completion:** delete the `MED0` row from the backlog table in `.claude/rules/development-plan.md`.
4. **DO NOT deploy** `master`→`main` (unbuilt conduit brain files live on master).
5. The first per-question token-draw increase (the acceptance vision call) is negligible; the real
   Agent-SDK pool draw starts at LAB2's bulk reads — flagged there, not here.
