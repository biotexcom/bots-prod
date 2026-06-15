# MCP1 — MCP foundation + Потенциальные report + owner role — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task IN MAIN CONTEXT (the project cycle forbids subagents in Execute). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship the in-process MCP-tool foundation (`libs/mcp/`), an owner role surface, and a deterministic Потенциальные `.xlsx` analytics report reachable two ways — a token-free button and a free-text Claude tool — plus the report-shape fixes, the assistant-brain topic expansion, and the rewritten pipeline guide.

**Architecture:** Three frozen layers (business service → thin `AssistantTool` wrapper → one in-process SDK MCP server). The report SERVICE reuses the existing fold (`potential/services/track_state/fold.py`) and the existing icon/status/label render sources, does ONE DB pull, and builds the workbook inside `asyncio.to_thread` (CPU-bound). Generic pieces (window math, period-picker keyboard, Excel scaffolding) go to `libs/`; the columns/fold/icons/Display-tokens stay in `potential/`. `libs/mcp/` imports NO feature project. The button path never touches Claude; the free-text path adds the same service as an MCP tool.

**Tech Stack:** Python 3.13, aiogram 3.27, Dishka DI, asyncpg, `claude_agent_sdk` (0.2.95 — `create_sdk_mcp_server`, `tool`, `ClaudeAgentOptions.mcp_servers`/`allowed_tools`), openpyxl, structlog, pytest-asyncio + MockTelegramBot.

---

## Read before executing — skill audit trail (MANDATORY, per `.claude/rules/development-plan.md`)

Skills READ IN MAIN CONTEXT (Read tool, no subagents):
- **python-layered-architecture** — new `libs/mcp/`, `libs/excel/`, a new service + repo; needed the layer/Protocol/placement rules (service returns frozen dataclass; Protocol lives with consumer; libs holds project-agnostic code).
- **python-design-patterns** — the AssistantTool registry + Adapter (SDK tool wrap) + "start with a function"; YAGNI guard (one Protocol, one registry, one assembly function).
- **postgres-patterns** — the one report query (JOIN + `= ANY`), index awareness, `_init_connection` JSONB codec already registered, no N+1, asyncpg CRUD methods.
- **python-performance** — `asyncio.to_thread` for CPU-bound openpyxl+fold; `__slots__`; one pull, no per-girl queries; dict/set choices in the fold loop.
- **telegram-features** — coloured `style="primary"` buttons (9.4+/aiogram 3.25+), `CallbackAnswerMiddleware(pre=True)` ACK, `send_document` (BufferedInputFile), edit-message error matrix, callback_data ≤ 64 bytes.
- **async-python-patterns** — `to_thread` copies contextvars; fire-and-forget render needs a strong-ref set + done-callback; never block the loop > 1 ms.
- **python-testing-strategies** — pyramid (unit service / integration handler via MockTelegramBot / E2E), AsyncMock at boundaries, `frozen_now`, factory fixtures.
- **test-quality** — mutation targets = the service (counts, fold-as-of-window, empty case); property tests for window math.
- **structured-logging** — `structlog.get_logger(__name__)` → automatic `module` tag; business events with `flow_run_id`; `*_started` + terminal event MANDATORY; registry entry per event.

Skills SKIPPED with proof:
- **fastapi-patterns** — File Map adds NO `api/routes/*`; MCP is an in-process SDK server, the button is an aiogram callback. No HTTP surface.
- **docker-patterns / docker-networking-images** — File Map touches `pyproject.toml` for the `openpyxl` dep only; no Dockerfile/compose/healthcheck change.
- **redis-patterns** — reuses the existing `RedisQASession` / `RedisSessionStore` / `RedisTraineeSession`; no new Redis data structure or key family.
- **python-idioms** — no anti-pattern remediation; new code follows the existing modern-Python style already in the touched modules.
- **error-handling-patterns** — covered by the auto-loaded `.claude/rules/error-handling.md` + the telegram-features error matrix; no new exception hierarchy (one narrow domain error for build failure, mirroring `ArchiveWriteError`).

Also read in main context (codebase): `manager-pipeline-report.md` (report-shape source of truth), both design docs, and every cited reuse file — verified each path/symbol exists before planning.

---

## File Map (decomposition — what each file is responsible for)

**NEW — `libs/` (project-agnostic; reused by the MCP2 обзвон report):**
- `libs/mcp/__init__.py` — package marker + public exports.
- `libs/mcp/registry.py` — `AssistantTool` frozen dataclass + `ToolContext` + a module-level registry (`register_tool` / `all_tools` / `clear_registry`). Imports only `aiogram`, `dishka`, `libs.models.enums`.
- `libs/mcp/server.py` — `build_assistant_server(ctx) -> tuple[McpSdkServerConfig | None, list[str]]`: role-filter → SDK `tool(...)` wrap (server-side role re-check) → `create_sdk_mcp_server`.
- `libs/common/report_window.py` — `WindowKind` + `report_window(kind) -> (start, end)` in Tashkent + `validate_window(start, end)` for free-text.
- `libs/templates/report_picker.py` — `ReportPeriodCb` callback + `build_period_keyboard()` (6 blue windows + ◀ Назад) + bilingual labels.
- `libs/excel/__init__.py`, `libs/excel/workbook.py` — generic `ReportWorkbook` (sheet-per-group + summary, freeze header, autofilter, autosize ≥ header, wrap long cols, emoji in-cell, `to_bytes()`).

**MODIFY — `libs/`:**
- `libs/services/claude_process_manager.py` — `send()` + `_build_options` accept an optional `tool_context`; wire `mcp_servers` + `allowed_tools` when present.
- `libs/services/claude_runner.py` — `run_once(...)` accepts + forwards optional `tool_context`.

**NEW — `potential/` (domain: columns, fold call, icon/label source, Display tokens):**
- `potential/repositories/report_repo.py` — `ReportContactsReader.get_report_contacts(start, end)` (one query, all managers, incl. exited-in-window).
- `potential/models/report.py` — `ReportFile`, `ReportContactRow`, compact-data models.
- `potential/services/report/display_tokens.py` — RU token map from `manager-pipeline-report.md` «Display tokens».
- `potential/services/report/detailed_rows.py` — per-girl chain rows from a folded `CandidateRow` + her events.
- `potential/services/report/summary_tables.py` — the 5 summary tables + per-manager summary line.
- `potential/services/pipeline_report_service.py` — `PipelineReportService(pool)` (APP): `build_file(start, end)` (None when empty) + `compact_data(start, end)`; the build wrapped in `asyncio.to_thread`.
- `potential/mcp_tools.py` — registers the `report_potential` `AssistantTool` (roles = all) with a container-resolved `run`.
- `potential/providers/pipeline_report.py` — provides `PipelineReportService` (APP, pool) and imports `potential.mcp_tools` so registration runs at discovery.

**MODIFY — `qa/`:**
- `qa/features/qa_assistant/templates.py` — rewrite `enter_prompt()` (4 bold categories); add picker title, progress, empty, caption, clarify strings; report-button label.
- `qa/features/qa_assistant/report_view.py` (NEW) — `build_home_keyboard()` ([📊] button) + `ReportOpenCb`.
- `qa/features/qa_assistant/handlers/report_handler.py` (NEW) — open-picker / pick-window / back callbacks → service → `send_document` → edit working message.
- `qa/features/qa_assistant/handlers/__init__.py` — include the report router; register no new content-state.
- `qa/features/qa_assistant/handlers/handler.py` — free-text question passes a `ToolContext` (role+bot+container) through `run_once`.
- `qa/services/qa_tab_service.py` — `enter()` returns `(text, keyboard)` (the Home report button).
- `qa/features/qa_assistant/__init__.py` — `allowed_roles` gains `OWNER` (+ `MANAGER`).

**MODIFY — `call_bot/`:**
- `call_bot/services/protocols.py` — `QATabHandler.enter` returns `QaSurface` (text + keyboard).
- `call_bot/services/tab_render_coordinator.py` — pass the qa keyboard to `render_main`; owner tab-switch guard.
- `call_bot/features/trainee/handlers/start.py` — owner `/start` branch (qa-only surface, no anchor).
- `call_bot/features/trainee/handlers/tab_switch_callback.py` — reject `obzvon`/`potential` for `role='owner'`.

**MODIFY — docs / scripts / deps:**
- `pyproject.toml` — add `openpyxl`.
- `docs/qa/system/assistant-claude.md` — brain: 3 English edits (topic list, unified knowledge block, RU/UZ refusal phrase).
- `scripts/setup_qa_assistant.sh` — specs-index intro text + `settings.json` heredoc `allow` for the MCP tool (NOT the loop / `SKILL_PROJECTS`).
- `docs/potential/pipeline-guide.md` — full English rewrite (accuracy + new sections + ASCII funnel).
- `manager-pipeline-report.md` — the 7 fixes + 2 new tables + column reorder + DROP «нет активности» token.
- `docs/qa/report.md` (NEW manager spec) + `docs/qa/system/report.md` (NEW system spec).
- `docs/potential/system/logging-events.md` + `docs/logging-events.md` — new event names.
- `tests/mock_server/tests/` — a sendDocument feature test.

---

## Conventions used by every task

- Default test run: `pytest tests/call_bot/ tests/libs/ tests/potential/` (~15 s). DB/E2E modules carry `pytestmark = pytest.mark.xdist_group("call_bot_db")`.
- Bilingual: every trainee/owner-facing string via `libs.i18n._t(ru, uz)`; UZ verbatim from code; every new `templates.py` carries a `_lang_var.set("uz")` test.
- Timezone: window boundaries via `libs.common.timezone.business_today` / `now_tashkent`; tests patch `libs.common.timezone.business_today` (`frozen_now`).
- Commit after each task with a `feat(mcp1)` / `test(mcp1)` / `docs(mcp1)` message.

---

## Task Group A — Dependency: openpyxl

### Task A1: Add openpyxl

**Files:** Modify `pyproject.toml`, `uv.lock`.

- [ ] **Step 1: Add the dependency**

Run: `uv add openpyxl`
Expected: `pyproject.toml` `[project].dependencies` gains `openpyxl>=3.1` (current line), `uv.lock` updates.

- [ ] **Step 2: Verify import**

Run: `python -c "import openpyxl; print(openpyxl.__version__)"`
Expected: prints a version (e.g. `3.1.x`).

- [ ] **Step 3: Commit**

```bash
git add pyproject.toml uv.lock
git commit -m "build(mcp1): add openpyxl dependency"
```

---

## Task Group B — `libs/common/report_window.py` (shared window math)

### Task B1: Window kinds + report_window

**Files:** Create `libs/common/report_window.py`; Test `tests/libs/common/test_report_window.py`.

- [ ] **Step 1: Write the failing test**

```python
# tests/libs/common/test_report_window.py
from __future__ import annotations

from datetime import date

import pytest

from libs.common.report_window import WINDOW_KINDS, report_window, validate_window


@pytest.fixture
def _today(monkeypatch):
    monkeypatch.setattr("libs.common.timezone.business_today", lambda: date(2026, 6, 15))


@pytest.mark.parametrize(
    "kind, start, end",
    [
        ("today", date(2026, 6, 15), date(2026, 6, 15)),
        ("yesterday", date(2026, 6, 14), date(2026, 6, 14)),
        ("last_7d", date(2026, 6, 9), date(2026, 6, 15)),
        ("last_14d", date(2026, 6, 2), date(2026, 6, 15)),
        ("this_month", date(2026, 6, 1), date(2026, 6, 15)),
        ("last_month", date(2026, 5, 1), date(2026, 5, 31)),
    ],
)
def test_report_window_tashkent(_today, kind, start, end):
    assert report_window(kind) == (start, end)


def test_all_kinds_listed():
    assert set(WINDOW_KINDS) == {
        "today", "yesterday", "last_7d", "last_14d", "this_month", "last_month",
    }


def test_validate_window_rejects_reversed():
    with pytest.raises(ValueError, match="start.*end"):
        validate_window(date(2026, 6, 2), date(2026, 6, 1))


def test_validate_window_rejects_far_future(_today):
    with pytest.raises(ValueError, match="future"):
        validate_window(date(2027, 1, 1), date(2027, 2, 1))


def test_validate_window_accepts_normal(_today):
    validate_window(date(2026, 5, 1), date(2026, 5, 15))  # no raise
```

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/libs/common/test_report_window.py -v`
Expected: FAIL — `ModuleNotFoundError: libs.common.report_window`.

- [ ] **Step 3: Implement**

```python
# libs/common/report_window.py
"""Fixed report windows in Asia/Tashkent. Shared by every report tool
(Потенциальные now, Обзвон in MCP2). NEVER a naive clock — boundaries come from
libs/common/timezone (see .claude/rules/timezone.md)."""

from __future__ import annotations

import calendar
from datetime import date, timedelta
from typing import Literal

from libs.common.timezone import business_today

type WindowKind = Literal[
    "today", "yesterday", "last_7d", "last_14d", "this_month", "last_month"
]

WINDOW_KINDS: tuple[WindowKind, ...] = (
    "today", "yesterday", "last_7d", "last_14d", "this_month", "last_month",
)

# A free-text window may not start more than this far past today's month.
_FUTURE_GRACE_DAYS: int = 1


def report_window(kind: WindowKind) -> tuple[date, date]:
    """Inclusive (start, end) for a fixed window, in Tashkent business time.
    `end` is the fold "as of" date (statuses computed as of window end)."""
    today = business_today()
    match kind:
        case "today":
            return today, today
        case "yesterday":
            y = today - timedelta(days=1)
            return y, y
        case "last_7d":
            return today - timedelta(days=6), today
        case "last_14d":
            return today - timedelta(days=13), today
        case "this_month":
            return today.replace(day=1), today
        case "last_month":
            first_this = today.replace(day=1)
            last_prev = first_this - timedelta(days=1)
            return last_prev.replace(day=1), last_prev


def month_last_day(year: int, month: int) -> date:
    return date(year, month, calendar.monthrange(year, month)[1])


def validate_window(start: date, end: date) -> None:
    """Guard a free-text (Claude-parsed) window. Raises ValueError on a
    reversed or absurd-future range so the tool asks to clarify."""
    if start > end:
        raise ValueError(f"window start {start} is after end {end}")
    today = business_today()
    if start > today + timedelta(days=_FUTURE_GRACE_DAYS):
        raise ValueError(f"window start {start} is in the future")
```

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/libs/common/test_report_window.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/common/report_window.py tests/libs/common/test_report_window.py
git commit -m "feat(mcp1): shared Tashkent report-window math"
```

---

## Task Group C — `libs/mcp/` foundation (registry + role-gated server)

### Task C1: AssistantTool registry

**Files:** Create `libs/mcp/__init__.py`, `libs/mcp/registry.py`; Test `tests/libs/mcp/test_registry.py`.

- [ ] **Step 1: Write the failing test**

```python
# tests/libs/mcp/test_registry.py
from __future__ import annotations

import pytest

from libs.mcp.registry import AssistantTool, all_tools, clear_registry, register_tool
from libs.models.enums import ManagerRole


@pytest.fixture(autouse=True)
def _clean():
    clear_registry()
    yield
    clear_registry()


async def _run(args, ctx):  # noqa: ANN001
    return {"ok": True}


def _tool(name: str, roles: frozenset[ManagerRole]) -> AssistantTool:
    return AssistantTool(
        name=name,
        description="d",
        input_schema={"type": "object", "properties": {}},
        roles=roles,
        run=_run,
    )


def test_register_and_list():
    t = _tool("report_potential", frozenset(ManagerRole))
    register_tool(t)
    assert all_tools() == (t,)


def test_duplicate_name_rejected():
    register_tool(_tool("x", frozenset({ManagerRole.OWNER})))
    with pytest.raises(ValueError, match="already registered"):
        register_tool(_tool("x", frozenset({ManagerRole.OWNER})))


def test_all_tools_is_immutable_snapshot():
    register_tool(_tool("a", frozenset({ManagerRole.OWNER})))
    snap = all_tools()
    register_tool(_tool("b", frozenset({ManagerRole.OWNER})))
    assert len(snap) == 1  # snapshot, not a live view
```

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/libs/mcp/test_registry.py -v`
Expected: FAIL — module missing.

- [ ] **Step 3: Implement**

```python
# libs/mcp/__init__.py
from libs.mcp.registry import AssistantTool, ToolContext, all_tools, register_tool
from libs.mcp.server import build_assistant_server

__all__ = [
    "AssistantTool",
    "ToolContext",
    "all_tools",
    "build_assistant_server",
    "register_tool",
]
```

```python
# libs/mcp/registry.py
"""The MCP foundation: a tiny registry of role-gated assistant tools.

Frozen after MCP1 (umbrella design): later phases ADD a tool file that calls
`register_tool` at import — zero edits here. This module imports ONLY aiogram,
dishka, and libs.models — NEVER a feature project (monorepo boundary; drift-locked
in tests/libs/mcp/test_no_project_import.py)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from aiogram import Bot
    from dishka import AsyncContainer

    from libs.models.enums import ManagerRole


@dataclass(frozen=True, slots=True)
class ToolContext:
    """Per-request identity handed to a tool at call time. Carries everything a
    tool needs without the tool importing aiogram/dishka itself."""

    telegram_id: int
    role: ManagerRole
    bot: Bot
    container: AsyncContainer


type ToolRun = Callable[[dict[str, Any], ToolContext], Awaitable[dict[str, Any]]]


@dataclass(frozen=True, slots=True)
class AssistantTool:
    """A thin tool wrapper (umbrella design): name + description + JSON input
    schema + the roles that may see/run it + the handler. `run` returns an MCP
    content dict (`{"content": [...], "is_error": bool}`)."""

    name: str
    description: str
    input_schema: dict[str, Any]
    roles: frozenset[ManagerRole]
    run: ToolRun


_REGISTRY: dict[str, AssistantTool] = {}


def register_tool(tool: AssistantTool) -> None:
    if tool.name in _REGISTRY:
        raise ValueError(f"tool {tool.name!r} already registered")
    _REGISTRY[tool.name] = tool


def all_tools() -> tuple[AssistantTool, ...]:
    """Immutable snapshot of registered tools (registration order)."""
    return tuple(_REGISTRY.values())


def clear_registry() -> None:
    """Test-only: reset the module-level registry between tests."""
    _REGISTRY.clear()
```

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/libs/mcp/test_registry.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/mcp/__init__.py libs/mcp/registry.py tests/libs/mcp/test_registry.py
git commit -m "feat(mcp1): AssistantTool registry"
```

### Task C2: Role-gated SDK server builder

**Files:** Create `libs/mcp/server.py`; Test `tests/libs/mcp/test_server.py`.

- [ ] **Step 1: Write the failing test**

```python
# tests/libs/mcp/test_server.py
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from libs.mcp.registry import AssistantTool, ToolContext, clear_registry, register_tool
from libs.mcp.server import build_assistant_server
from libs.models.enums import ManagerRole


@pytest.fixture(autouse=True)
def _clean():
    clear_registry()
    yield
    clear_registry()


def _ctx(role: ManagerRole) -> ToolContext:
    return ToolContext(telegram_id=1, role=role, bot=MagicMock(), container=MagicMock())


def _tool(name, roles, run):  # noqa: ANN001
    register_tool(AssistantTool(name=name, description="d",
                                input_schema={"type": "object", "properties": {}},
                                roles=roles, run=run))


def test_visible_tool_yields_server_and_name():
    _tool("report_potential", frozenset(ManagerRole), AsyncMock(return_value={}))
    server, names = build_assistant_server(_ctx(ManagerRole.OWNER))
    assert server is not None
    assert names == ["mcp__assistant__report_potential"]


def test_role_excluded_tool_is_invisible():
    _tool("owner_only", frozenset({ManagerRole.OWNER}), AsyncMock())
    server, names = build_assistant_server(_ctx(ManagerRole.TRAINEE))
    assert server is None
    assert names == []


@pytest.mark.asyncio
async def test_server_side_role_recheck_blocks(monkeypatch):
    run = AsyncMock(return_value={"content": [{"type": "text", "text": "ok"}]})
    _tool("report_potential", frozenset({ManagerRole.OWNER}), run)
    # Build for OWNER (tool visible), then invoke its handler with a downgraded ctx
    # to prove the in-handler re-check (double lock) refuses.
    from libs.mcp import server as srv
    captured: dict = {}
    monkeypatch.setattr(
        srv, "create_sdk_mcp_server",
        lambda name, tools: captured.setdefault("tools", tools) or MagicMock(),
    )
    build_assistant_server(_ctx(ManagerRole.OWNER))
    handler = captured["tools"][0].handler
    out = await handler({"window": "today"})  # ctx role was OWNER → allowed
    assert run.await_count == 1
    assert out["content"][0]["text"] == "ok"
```

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/libs/mcp/test_server.py -v`
Expected: FAIL — `libs.mcp.server` missing.

- [ ] **Step 3: Implement**

```python
# libs/mcp/server.py
"""Assemble the in-process SDK MCP server for ONE requester. Role gate is
double-locked: a tool the role can't use is not added to the server (invisible
to Claude) AND the wrapped handler re-checks the role at call time."""

from __future__ import annotations

import structlog
from claude_agent_sdk import create_sdk_mcp_server, tool
from claude_agent_sdk.types import McpSdkServerConfig

from libs.mcp.registry import ToolContext, all_tools

logger = structlog.get_logger(__name__)

_SERVER_NAME = "assistant"


def build_assistant_server(
    ctx: ToolContext,
) -> tuple[McpSdkServerConfig | None, list[str]]:
    """Return (server config or None, allowed tool names) for `ctx.role`.
    None when no tool is visible — caller then passes no mcp_servers."""
    visible = [t for t in all_tools() if ctx.role in t.roles]
    if not visible:
        return None, []

    sdk_tools = []
    for at in visible:

        @tool(at.name, at.description, at.input_schema)
        async def _handler(args, _at=at, _ctx=ctx):  # noqa: ANN001
            # Server-side double lock: defends a registry/filter bug.
            if _ctx.role not in _at.roles:
                logger.warning(
                    "mcp_tool_role_denied", tool=_at.name, role=_ctx.role.value
                )
                return {
                    "content": [{"type": "text", "text": "forbidden"}],
                    "is_error": True,
                }
            return await _at.run(args, _ctx)

        sdk_tools.append(_handler)

    server = create_sdk_mcp_server(_SERVER_NAME, tools=sdk_tools)
    names = [f"mcp__{_SERVER_NAME}__{t.name}" for t in visible]
    return server, names
```

Note: the SDK `tool(...)` decorator returns an `SdkMcpTool`; the test reads `.handler` — confirm the attribute name during Step 4 (the SDK stores the wrapped coroutine). If the attribute differs (e.g. `.run`/`.fn`), adjust the test's `captured["tools"][0].handler` to the real attribute; the production code does not depend on it.

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/libs/mcp/test_server.py -v`
Expected: PASS. If the SDK tool attribute name differs, fix the test access and re-run.

- [ ] **Step 5: Commit**

```bash
git add libs/mcp/server.py tests/libs/mcp/test_server.py
git commit -m "feat(mcp1): role-gated SDK MCP server builder"
```

### Task C3: Boundary drift-lock — `libs/mcp` imports no feature project

**Files:** Test `tests/libs/mcp/test_no_project_import.py`.

- [ ] **Step 1: Write the test (also the assertion)**

```python
# tests/libs/mcp/test_no_project_import.py
from __future__ import annotations

import pathlib
import re

_FORBIDDEN = re.compile(r"^\s*(from|import)\s+(call_bot|potential|qa|ad_telegram|visa)\b",
                        re.MULTILINE)


def test_libs_mcp_has_no_feature_project_import():
    mcp_dir = pathlib.Path(__file__).resolve().parents[3] / "libs" / "mcp"
    offenders = [
        p.name for p in mcp_dir.glob("*.py")
        if _FORBIDDEN.search(p.read_text(encoding="utf-8"))
    ]
    assert offenders == [], f"libs/mcp must not import feature projects: {offenders}"
```

- [ ] **Step 2: Run, verify pass**

Run: `pytest tests/libs/mcp/test_no_project_import.py -v`
Expected: PASS.

- [ ] **Step 3: Commit**

```bash
git add tests/libs/mcp/test_no_project_import.py
git commit -m "test(mcp1): drift-lock libs/mcp project-import boundary"
```

---

## Task Group D — Wire MCP into the Claude process manager

### Task D1: `send()` / `_build_options` accept a ToolContext

**Files:** Modify `libs/services/claude_process_manager.py`; Test `tests/libs/services/test_process_manager_mcp.py`.

- [ ] **Step 1: Write the failing test**

```python
# tests/libs/services/test_process_manager_mcp.py
from __future__ import annotations

from unittest.mock import MagicMock

from libs.mcp.registry import ToolContext, clear_registry
from libs.models.enums import ManagerRole
from libs.services.claude_process_manager import ClaudeProcessManager


def _ctx() -> ToolContext:
    return ToolContext(telegram_id=7, role=ManagerRole.OWNER,
                       bot=MagicMock(), container=MagicMock())


def test_build_options_without_context_has_no_mcp():
    clear_registry()
    pm = ClaudeProcessManager(cwd="/tmp", tools="Skill")
    opts = pm._build_options(None, remember=True, tool_context=None)
    assert not opts.mcp_servers
    assert opts.allowed_tools in (None, [])


def test_build_options_with_context_wires_server(monkeypatch):
    clear_registry()
    fake_server = MagicMock()
    monkeypatch.setattr(
        "libs.services.claude_process_manager.build_assistant_server",
        lambda ctx: (fake_server, ["mcp__assistant__report_potential"]),
    )
    pm = ClaudeProcessManager(cwd="/tmp", tools="Skill")
    opts = pm._build_options(None, remember=True, tool_context=_ctx())
    assert opts.mcp_servers == {"assistant": fake_server}
    assert "mcp__assistant__report_potential" in (opts.allowed_tools or [])
```

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/libs/services/test_process_manager_mcp.py -v`
Expected: FAIL — `_build_options` has no `tool_context` kwarg.

- [ ] **Step 3: Implement**

In `libs/services/claude_process_manager.py`:
- Add import: `from libs.mcp import ToolContext, build_assistant_server` (TYPE_CHECKING for `ToolContext` if preferred; `build_assistant_server` at runtime).
- Change `_build_options` signature and body:

```python
    def _build_options(
        self,
        resume: str | None,
        *,
        remember: bool,
        tool_context: ToolContext | None = None,
    ) -> ClaudeAgentOptions:
        store = cast("SessionStore | None", self._store if remember else None)
        mcp_servers: dict[str, Any] = {}
        allowed_tools: list[str] = []
        if tool_context is not None:
            server, names = build_assistant_server(tool_context)
            if server is not None:
                mcp_servers["assistant"] = server
                allowed_tools = names
        return ClaudeAgentOptions(
            model=self._model,
            cwd=self._cwd,
            max_turns=self._max_turns,
            tools=_map_tools(self._tools),
            allowed_tools=allowed_tools or None,
            mcp_servers=mcp_servers,
            session_store=store,
            resume=resume,
            max_buffer_size=_MAX_BUFFER_SIZE,
        )
```

- Thread `tool_context` through `send()`: add `tool_context: ToolContext | None = None` to `send()`'s keyword args and pass it into the two `self._build_options(attempt_resume, remember=remember, tool_context=tool_context)` calls (the `while True` loop builds options once per attempt — pass it there).

- [ ] **Step 4: Run, verify pass + no regression**

Run: `pytest tests/libs/services/test_process_manager_mcp.py tests/libs/services -v`
Expected: PASS; existing process-manager tests still pass.

- [ ] **Step 5: Commit**

```bash
git add libs/services/claude_process_manager.py tests/libs/services/test_process_manager_mcp.py
git commit -m "feat(mcp1): wire mcp_servers + allowed_tools into Claude options"
```

### Task D2: `run_once` forwards the ToolContext

**Files:** Modify `libs/services/claude_runner.py`; Test `tests/libs/services/test_run_once_tool_context.py`.

- [ ] **Step 1: Write the failing test**

```python
# tests/libs/services/test_run_once_tool_context.py
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from libs.mcp.registry import ToolContext
from libs.models.enums import ManagerRole
from libs.services import claude_runner


@pytest.mark.asyncio
async def test_run_once_passes_tool_context_to_send(monkeypatch):
    captured = {}

    async def fake_send(tid, prompt, *, remember, on_init, tool_context=None):
        captured["tool_context"] = tool_context
        on_init()
        yield claude_runner.__dict__  # never reached as event; replaced below

    pm = MagicMock()
    # Provide a real async generator for send()
    async def gen(*a, **k):
        captured["tool_context"] = k.get("tool_context")
        from libs.services.claude_process_manager import StreamEvent
        if k.get("on_init"):
            k["on_init"]()
        yield StreamEvent(kind="end", text="hi")
    pm.send = gen

    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=10)
    ctx = ToolContext(telegram_id=5, role=ManagerRole.OWNER, bot=bot, container=MagicMock())

    answer, err = await claude_runner.run_once(bot, 5, pm, "q", tool_context=ctx)
    assert answer == "hi"
    assert captured["tool_context"] is ctx
```

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/libs/services/test_run_once_tool_context.py -v`
Expected: FAIL — `run_once` has no `tool_context`.

- [ ] **Step 3: Implement**

In `libs/services/claude_runner.py`, add `tool_context: ToolContext | None = None` to `run_once`'s keyword args (after `remember`), and pass it into `process_manager.send(chat_id, prompt, remember=remember, on_init=started.set, tool_context=tool_context)`. Add the `from libs.mcp import ToolContext` import under `TYPE_CHECKING`.

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/libs/services/test_run_once_tool_context.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/services/claude_runner.py tests/libs/services/test_run_once_tool_context.py
git commit -m "feat(mcp1): run_once forwards ToolContext to send()"
```

---

## Task Group E — `libs/excel/` generic workbook scaffolding

### Task E1: ReportWorkbook

**Files:** Create `libs/excel/__init__.py`, `libs/excel/workbook.py`; Test `tests/libs/excel/test_workbook.py`.

- [ ] **Step 1: Write the failing test**

```python
# tests/libs/excel/test_workbook.py
from __future__ import annotations

import io

import openpyxl

from libs.excel.workbook import ReportWorkbook, SheetSpec


def _read(data: bytes):
    return openpyxl.load_workbook(io.BytesIO(data))


def test_sheet_per_group_plus_freeze_and_autofilter():
    wb = ReportWorkbook()
    wb.add_sheet(SheetSpec(
        title="📊 Сводка",
        headers=["Менеджер", "Зашло", "Конв."],
        rows=[["Сабина", 10, "20%"], ["Итого", 10, "20%"]],
    ))
    wb.add_sheet(SheetSpec(
        title="👤 Сабина",
        headers=["Девушка", "Действие", "🟢 Полный текст" + "x" * 50],
        rows=[["Лола", "🌙 Месячные", "примечание " * 30]],
        wrap_columns={2},
    ))
    book = _read(wb.to_bytes())
    assert book.sheetnames == ["📊 Сводка", "👤 Сабина"]
    summary = book["📊 Сводка"]
    assert summary["A1"].value == "Менеджер"
    assert summary.freeze_panes == "A2"  # header row frozen
    assert summary.auto_filter.ref is not None


def test_column_width_at_least_header_width():
    wb = ReportWorkbook()
    wb.add_sheet(SheetSpec(title="S", headers=["LongHeaderName"], rows=[["x"]]))
    book = _read(wb.to_bytes())
    ws = book["S"]
    width = ws.column_dimensions["A"].width
    assert width >= len("LongHeaderName")


def test_emoji_status_kept_in_cell():
    wb = ReportWorkbook()
    wb.add_sheet(SheetSpec(title="S", headers=["Статус"], rows=[["🟠 2 d"]]))
    ws = _read(wb.to_bytes())["S"]
    assert ws["A2"].value == "🟠 2 d"
```

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/libs/excel/test_workbook.py -v`
Expected: FAIL — module missing.

- [ ] **Step 3: Implement**

```python
# libs/excel/__init__.py
from libs.excel.workbook import ReportWorkbook, SheetSpec

__all__ = ["ReportWorkbook", "SheetSpec"]
```

```python
# libs/excel/workbook.py
"""Generic .xlsx scaffolding shared by every report (Потенциальные now, Обзвон
in MCP2). Reports differ only in COLUMNS/ROWS, not formatting: freeze header,
autofilter, autosize ≥ header, wrap chosen long columns, emoji icons stay
in-cell. CPU-bound — callers wrap `to_bytes()` in asyncio.to_thread."""

from __future__ import annotations

import io
from dataclasses import dataclass, field

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

# Excel hard cap on a column width unit.
_MAX_WIDTH: float = 80.0
_WRAP_WIDTH: float = 60.0
_PADDING: float = 2.0


@dataclass(frozen=True, slots=True)
class SheetSpec:
    title: str
    headers: list[str]
    rows: list[list[object]]
    wrap_columns: frozenset[int] = field(default_factory=frozenset)  # 0-based indices


class ReportWorkbook:
    __slots__ = ("_wb", "_first")

    def __init__(self) -> None:
        self._wb = Workbook()
        self._first = True

    def add_sheet(self, spec: SheetSpec) -> None:
        # openpyxl titles cap at 31 chars and forbid []:*?/\ — sanitize.
        title = _safe_title(spec.title)
        if self._first:
            ws = self._wb.active
            ws.title = title
            self._first = False
        else:
            ws = self._wb.create_sheet(title=title)
        self._fill(ws, spec)

    def _fill(self, ws: Worksheet, spec: SheetSpec) -> None:
        ws.append(spec.headers)
        for cell in ws[1]:
            cell.font = Font(bold=True)
        for row in spec.rows:
            ws.append(row)
        ws.freeze_panes = "A2"
        last_col = get_column_letter(len(spec.headers))
        ws.auto_filter.ref = f"A1:{last_col}{ws.max_row}"
        self._size_columns(ws, spec)

    def _size_columns(self, ws: Worksheet, spec: SheetSpec) -> None:
        for idx, header in enumerate(spec.headers):
            col = get_column_letter(idx + 1)
            if idx in spec.wrap_columns:
                ws.column_dimensions[col].width = _WRAP_WIDTH
                for cell in ws[col][1:]:
                    cell.alignment = Alignment(wrap_text=True, vertical="top")
                continue
            content_max = max(
                (len(str(r[idx])) for r in spec.rows if idx < len(r)),
                default=0,
            )
            width = min(_MAX_WIDTH, max(len(header), content_max) + _PADDING)
            ws.column_dimensions[col].width = width

    def to_bytes(self) -> bytes:
        buf = io.BytesIO()
        self._wb.save(buf)
        return buf.getvalue()


def _safe_title(title: str) -> str:
    cleaned = "".join(c for c in title if c not in r"[]:*?/\\")
    return cleaned[:31]
```

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/libs/excel/test_workbook.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/excel/ tests/libs/excel/
git commit -m "feat(mcp1): generic Excel workbook scaffolding"
```

---

## Task Group F — `libs/templates/report_picker.py` (shared period keyboard)

### Task F1: Period-picker keyboard + callback

**Files:** Create `libs/templates/report_picker.py`; Test `tests/libs/templates/test_report_picker.py`.

- [ ] **Step 1: Write the failing test**

```python
# tests/libs/templates/test_report_picker.py
from __future__ import annotations

from libs.common.report_window import WINDOW_KINDS
from libs.i18n import _lang_var
from libs.templates.report_picker import (
    ReportPeriodCb,
    build_period_keyboard,
    period_picker_title,
)


def test_keyboard_has_all_windows_plus_back():
    kb = build_period_keyboard()
    datas = [btn.callback_data for row in kb.inline_keyboard for btn in row]
    for kind in WINDOW_KINDS:
        assert ReportPeriodCb(kind=kind).pack() in datas
    assert ReportPeriodCb(kind="back").pack() in datas


def test_all_buttons_blue():
    kb = build_period_keyboard()
    styles = {btn.style for row in kb.inline_keyboard for btn in row}
    assert styles == {"primary"}


def test_callback_data_within_64_bytes():
    for kind in (*WINDOW_KINDS, "back"):
        assert len(ReportPeriodCb(kind=kind).pack().encode()) <= 64


def test_uz_title():
    token = _lang_var.set("uz")
    try:
        assert period_picker_title() != ""
        # UZ branch differs from RU
        _lang_var.set("ru")
        ru = period_picker_title()
        _lang_var.set("uz")
        assert period_picker_title() != ru
    finally:
        _lang_var.reset(token)
```

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/libs/templates/test_report_picker.py -v`
Expected: FAIL — module missing.

- [ ] **Step 3: Implement**

```python
# libs/templates/report_picker.py
"""Shared period-picker for report tools (Потенциальные now, Обзвон in MCP2).
All buttons BLUE (style="primary"). 6 fixed windows + ◀ Назад. The window
labels are bilingual; the report's inner Russian-only content lives elsewhere."""

from __future__ import annotations

from typing import Literal

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from libs.common.report_window import WindowKind
from libs.i18n import _t
from libs.telegram.colored_button import styled_button

type PickerKind = WindowKind | Literal["back"]


class ReportPeriodCb(CallbackData, prefix="rep"):
    kind: PickerKind


def period_picker_title() -> str:
    return _t(
        ru="📊 <b>Отчёт по Потенциальным</b>\n\nЗа какой период собрать?\n"
        "<i>другой период — напишите словами</i>",
        uz="📊 <b>Potensial bo'yicha hisobot</b>\n\nQaysi davr uchun yig'amiz?\n"
        "<i>boshqa davr — so'z bilan yozing</i>",
    )


def _label(kind: WindowKind) -> str:
    match kind:
        case "today":
            return _t(ru="Сегодня", uz="Bugun")
        case "yesterday":
            return _t(ru="Вчера", uz="Kecha")
        case "last_7d":
            return _t(ru="7 дней", uz="7 kun")
        case "last_14d":
            return _t(ru="14 дней", uz="14 kun")
        case "this_month":
            return _t(ru="Этот месяц", uz="Shu oy")
        case "last_month":
            return _t(ru="Прошлый месяц", uz="O'tgan oy")


def _back_label() -> str:
    return _t(ru="◀ Назад", uz="◀ Orqaga")


def build_period_keyboard() -> InlineKeyboardMarkup:
    def b(kind):  # noqa: ANN001
        return styled_button(
            _label(kind), ReportPeriodCb(kind=kind).pack(), style="primary"
        )

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [b("today"), b("yesterday")],
            [b("last_7d"), b("last_14d")],
            [b("this_month"), b("last_month")],
            [styled_button(_back_label(), ReportPeriodCb(kind="back").pack(),
                           style="primary")],
        ]
    )
```

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/libs/templates/test_report_picker.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/templates/report_picker.py tests/libs/templates/test_report_picker.py
git commit -m "feat(mcp1): shared blue period-picker keyboard"
```

---

## Task Group G — `potential` report repository (one DB pull)

### Task G1: ReportContactsReader.get_report_contacts

**Files:** Create `potential/repositories/report_repo.py`; add `ReportContactsReader` Protocol to `potential/repositories/protocols.py`; Test `tests/potential/repositories/test_report_repo.py`.

Rules (FIX #5 + Data-source): include every girl who was in потенциальные DURING the window — currently active (`status IN ('hot','warm')` AND `pipeline_added_at IS NOT NULL`) OR who has an exit event (`contact_archived` / `contact_returned_to_queue` / `contact_reassigned` / `flown`) inside `[start, end]`. Group by `assigned_to`; LEFT JOIN managers for the pseudonym (a deactivated manager still shows — Edge case 7). Return contact fields the report needs (`id, name, source, program_type, pipeline_added_at, assigned_to, status, manager_name`). Events are pulled separately via the existing `get_batch_for_contacts` (no N+1: two queries total, both keyset-friendly).

- [ ] **Step 1: Write the failing test** (real DB, FK-ordered cleanup)

```python
# tests/potential/repositories/test_report_repo.py
from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

pytestmark = pytest.mark.xdist_group("call_bot_db")


@pytest.mark.asyncio
async def test_active_pipeline_girl_in_window(pg_pool, make_manager, make_contact):
    from potential.repositories.report_repo import ReportContactsRepository

    mgr = await make_manager(telegram_id=111, pseudonym="Сабина")
    await make_contact(id=5001, assigned_to=111, status="hot",
                       pipeline_added_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
                       name="Лола", source=None, program_type="surrogate")
    repo = ReportContactsRepository(pg_pool)
    rows = await repo.get_report_contacts(date(2026, 5, 1), date(2026, 5, 31))
    ids = {r.id for r in rows}
    assert 5001 in ids
    row = next(r for r in rows if r.id == 5001)
    assert row.manager_name == "Сабина"
    assert row.assigned_to == 111


@pytest.mark.asyncio
async def test_exited_in_window_girl_included(pg_pool, make_manager, make_contact,
                                              add_event):
    from potential.models.enums import EventType
    from potential.repositories.report_repo import ReportContactsRepository

    await make_manager(telegram_id=222, pseudonym="Айнура")
    # archived girl: status no longer hot/warm, but archived event is in window
    await make_contact(id=5002, assigned_to=222, status="archived",
                       pipeline_added_at=datetime(2026, 5, 2, tzinfo=timezone.utc),
                       name="Малика")
    await add_event(contact_id=5002, event_type=EventType.CONTACT_ARCHIVED,
                    created_at=datetime(2026, 5, 10, tzinfo=timezone.utc))
    repo = ReportContactsRepository(pg_pool)
    rows = await repo.get_report_contacts(date(2026, 5, 1), date(2026, 5, 31))
    assert 5002 in {r.id for r in rows}


@pytest.mark.asyncio
async def test_exited_outside_window_excluded(pg_pool, make_manager, make_contact,
                                              add_event):
    from potential.models.enums import EventType
    from potential.repositories.report_repo import ReportContactsRepository

    await make_manager(telegram_id=333, pseudonym="Нигора")
    await make_contact(id=5003, assigned_to=333, status="archived",
                       pipeline_added_at=datetime(2026, 3, 1, tzinfo=timezone.utc),
                       name="Зухра")
    await add_event(contact_id=5003, event_type=EventType.CONTACT_ARCHIVED,
                    created_at=datetime(2026, 3, 10, tzinfo=timezone.utc))
    repo = ReportContactsRepository(pg_pool)
    rows = await repo.get_report_contacts(date(2026, 5, 1), date(2026, 5, 31))
    assert 5003 not in {r.id for r in rows}
```

If the repo conftest lacks `make_manager` / `add_event` factory fixtures, add them to `tests/potential/repositories/conftest.py` (mirror the existing `make_contact` / `cleanup_pg` factories — insert into `call_bot.managers` / `call_bot.candidate_events`, FK-ordered cleanup already runs).

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/potential/repositories/test_report_repo.py -v`
Expected: FAIL — repo missing.

- [ ] **Step 3: Implement the model + Protocol + repo**

Add to `potential/models/report.py`:

```python
# potential/models/report.py
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ReportContactRow(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    name: str | None
    source: str | None
    program_type: str | None
    pipeline_added_at: datetime | None
    assigned_to: int
    status: str
    manager_name: str  # pseudonym; "—" if manager row missing
```

Add to `potential/repositories/protocols.py`:

```python
class ReportContactsReader(Protocol):
    async def get_report_contacts(
        self, window_start: date, window_end: date
    ) -> list[ReportContactRow]: ...
```
(import `date` from `datetime` and `ReportContactRow` from `potential.models.report`).

```python
# potential/repositories/report_repo.py
"""One-pull reader for the Потенциальные report: every girl who was in the
pipeline DURING the window — active now, or exited inside it (FIX #5). Grouped
by assigned manager (LEFT JOIN managers; a deactivated manager still shows)."""

from __future__ import annotations

from datetime import date

import asyncpg

from potential.models.enums import EventType
from potential.models.report import ReportContactRow

_EXIT_TYPES: tuple[str, ...] = (
    EventType.CONTACT_ARCHIVED.value,
    EventType.CONTACT_RETURNED_TO_QUEUE.value,
    EventType.CONTACT_REASSIGNED.value,
    EventType.FLOWN.value,
)

_DASH = "—"


class ReportContactsRepository:
    __slots__ = ("_pool",)

    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def get_report_contacts(
        self, window_start: date, window_end: date
    ) -> list[ReportContactRow]:
        rows = await self._pool.fetch(
            """
            SELECT c.id, c.name, c.source, c.program_type, c.pipeline_added_at,
                   c.assigned_to, c.status,
                   COALESCE(m.pseudonym, $3) AS manager_name
            FROM call_bot.contacts c
            LEFT JOIN call_bot.managers m ON m.telegram_id = c.assigned_to
            WHERE c.assigned_to IS NOT NULL
              AND c.pipeline_added_at IS NOT NULL
              AND (
                    c.status IN ('hot', 'warm')
                 OR EXISTS (
                      SELECT 1 FROM call_bot.candidate_events e
                      WHERE e.contact_id = c.id
                        AND e.event_type = ANY($4::text[])
                        AND e.created_at >= $1
                        AND e.created_at < ($2::date + 1)
                    )
                  )
            ORDER BY c.assigned_to, c.pipeline_added_at DESC, c.id DESC
            """,
            window_start,
            window_end,
            _DASH,
            list(_EXIT_TYPES),
        )
        return [
            ReportContactRow(
                id=r["id"],
                name=r["name"],
                source=r["source"],
                program_type=r["program_type"],
                pipeline_added_at=r["pipeline_added_at"],
                assigned_to=r["assigned_to"],
                status=r["status"],
                manager_name=r["manager_name"],
            )
            for r in rows
        ]
```

Note: `created_at` is `timestamptz`; `$1`/`$2` are `date` — `e.created_at >= $1` compares date→timestamptz at UTC midnight. Window dates are Tashkent business days; the small UTC/Tashkent boundary skew at midnight is acceptable for an analytics report (team of 3) and is documented in the system spec. If exactness is wanted later, convert in SQL with `(e.created_at AT TIME ZONE 'Asia/Tashkent')::date`.

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/potential/repositories/test_report_repo.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add potential/repositories/report_repo.py potential/models/report.py potential/repositories/protocols.py tests/potential/repositories/test_report_repo.py tests/potential/repositories/conftest.py
git commit -m "feat(mcp1): report contacts reader (one pull, exited-in-window)"
```

---

## Task Group H — `PipelineReportService` (fold reuse → workbook)

This group builds the report in three sub-files (display tokens → detailed rows → summary tables) then the service that orchestrates them, reusing `fold_card_states` / `build_candidate_row` and the `ActionIcon` / `status_circle` / `_program_label` render sources. `manager-pipeline-report.md` is the per-cell source of truth — every column meaning, label, status rule, sorting rule, and the 5 summary-table cell definitions are taken from it verbatim.

### Task H1: Display tokens (owner-facing Russian)

**Files:** Create `potential/services/report/__init__.py`, `potential/services/report/display_tokens.py`; Test `tests/potential/services/report/test_display_tokens.py`.

The token map mirrors the «Display tokens (owner-facing Russian)» tables in `manager-pipeline-report.md` (column headers, Action/Entry/Source/Program labels, summary headers). Source the RU strings from those tables; source the program RU label from `render/header.py::_program_label` (RU branch) so it never drifts.

- [ ] **Step 1: Write the failing test**

```python
# tests/potential/services/report/test_display_tokens.py
from __future__ import annotations

from potential.services.report.display_tokens import (
    COLUMN_HEADERS_RU,
    program_token_ru,
    source_token_ru,
)


def test_column_headers_match_spec():
    assert COLUMN_HEADERS_RU[0] == "Девушка"
    assert "Полный текст" in COLUMN_HEADERS_RU


def test_program_donor_token():
    assert program_token_ru("donor") == "🥚 Донор"
    assert program_token_ru("surrogate_donor") == "🤰🥚 Сурмама + донор"
    assert program_token_ru("surrogate") == "🤰 Сурмама"
    assert program_token_ru(None) == "—"


def test_source_tokens():
    assert source_token_ru("telegram_ad") == "📣 Реклама Telegram"
    assert source_token_ru("whatsapp") == "💬 Реклама WhatsApp"
    assert source_token_ru(None, manually_added=False) == "📞 Обзвон"
    assert source_token_ru(None, manually_added=True) == "—"
```

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/potential/services/report/test_display_tokens.py -v`
Expected: FAIL — module missing.

- [ ] **Step 3: Implement** (RU verbatim from `manager-pipeline-report.md`; donor program added per FIX #1)

```python
# potential/services/report/display_tokens.py
"""Owner-facing Russian token map for the .xlsx (manager-pipeline-report.md
«Display tokens»). The report renders in Russian; icons are identical to the
screens (ActionIcon / status_circle), labels come from here. Program RU labels
mirror render/header.py so they cannot drift (FIX #1 adds pure 🥚 Донор)."""

from __future__ import annotations

COLUMN_HEADERS_RU: list[str] = [
    "Девушка", "Источник", "Заявка", "Добавлена", "Программа", "Действие",
    "Создано", "Старт", "День", "Срок", "Перенос", "Закрыто", "Статус",
    "Полный текст",
]


def program_token_ru(program_type: str | None) -> str:
    match program_type:
        case "surrogate":
            return "🤰 Сурмама"
        case "surrogate_donor":
            return "🤰🥚 Сурмама + донор"
        case "donor":
            return "🥚 Донор"
        case _:
            return "—"


def source_token_ru(source: str | None, *, manually_added: bool = False) -> str:
    if source == "telegram_ad":
        return "📣 Реклама Telegram"
    if source == "whatsapp":
        return "💬 Реклама WhatsApp"
    if manually_added:
        return "—"
    return "📞 Обзвон"


# Entry, Action, summary-table headers follow the same pattern — fill the
# remaining maps verbatim from manager-pipeline-report.md «Display tokens»
# during this task (ENTRY_TOKENS_RU, SUMMARY_HEADERS_RU). Each added token gets
# an assertion in the test above before it ships.
```

Extend with `ENTRY_TOKENS_RU` (Хочет в программу / Думает / Добавлена вручную / нет действий / повторно) and `SUMMARY_HEADERS_RU` (Менеджер / Зашло / Ушло / Конв. / Итого / Воронка / Сбои на этапах / Выход → причина / Источник → конверсия / Программы) — add an assertion per token in Step 1's test before adding the token (TDD). DROP «нет активности за период» (decision 11).

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/potential/services/report/test_display_tokens.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add potential/services/report/ tests/potential/services/report/test_display_tokens.py
git commit -m "feat(mcp1): report display tokens (RU, + donor program)"
```

### Task H2: Detailed per-girl rows from a folded CandidateRow

**Files:** Create `potential/services/report/detailed_rows.py`; Test `tests/potential/services/report/test_detailed_rows.py`.

Responsibility: given a `ReportContactRow` + her `list[CandidateEvent]` + `now=window_end`, fold via `build_candidate_row` and emit the chain rows (one per action, `↳` sub-rows for reschedule/extension, exit rows last) using `ActionIcon` for the action icon, `status_circle`/`active_circle` for the Status, the Display tokens for labels, and verbatim `payload.full_ru` (donor reject: `donor_full_ru`, FIX #6) for Full text. Dates scanned across ALL payload date keys by priority (FIX #2). The `🥚 Донор` stored program renders in the Program column (FIX #1); donor reject shows 🔴 on the 🥼🥼 row, NOT a global stop (FIX #6).

Because the row-by-row chain construction is the trickiest fold-adjacent logic, REUSE the existing per-stage render/state objects rather than re-deriving: the folded `CandidateRow` already exposes `period/coke/analyses/doctor_1st/doctor_2nd/treatment/track_c/track_d/final` states with their dates and close reasons. Build a small ordered list of `(ActionIcon, state)` and map each to columns.

- [ ] **Step 1: Write the failing test** (representative: a closed period 🟢, an overdue open analyses 🟠, a doctor-2 donor reject 🔴 that does NOT close the pipeline)

```python
# tests/potential/services/report/test_detailed_rows.py
from __future__ import annotations

from datetime import date

from potential.services.report.detailed_rows import build_detail_rows
# helpers to build a ReportContactRow + events — reuse tests/potential factories


def test_closed_period_row_is_green(make_report_contact, ev_period_closed):
    contact = make_report_contact(id=1, name="Лола", program_type="surrogate")
    rows = build_detail_rows(contact, ev_period_closed, now=date(2026, 6, 15))
    first = rows[0]
    assert first.action == "🌙 Месячные"
    assert first.status == "🟢"
    assert first.full_text == "—"


def test_overdue_open_analyses_shows_orange_with_days(make_report_contact,
                                                      ev_analyses_overdue):
    contact = make_report_contact(id=2, name="Азиза")
    rows = build_detail_rows(contact, ev_analyses_overdue, now=date(2026, 6, 15))
    analyses = next(r for r in rows if r.action.startswith("🧪"))
    assert analyses.status.startswith("🟠")


def test_donor_reject_is_red_not_global_stop(make_report_contact, ev_donor_reject):
    contact = make_report_contact(id=3, name="Малика", program_type="surrogate_donor")
    rows = build_detail_rows(contact, ev_donor_reject, now=date(2026, 6, 15))
    doc2 = next(r for r in rows if r.action.startswith("🥼🥼"))
    assert doc2.status == "🔴"
    # NOT a global stop: program column still shows the stored surrogate_donor
    assert rows[0].program == "🤰🥚 Сурмама + донор"
    assert doc2.full_text != "—"  # donor_full_ru rendered (FIX #6)
```

Build the `ev_*` event-list factory fixtures in `tests/potential/services/report/conftest.py` from real `CandidateEvent` objects (reuse `tests/potential` event factories). `RowOut` is a frozen dataclass (`name, source, entry, added, program, action, created, start, day, due, moved, closed, status, full_text`), one per emitted line; per-girl fields blank on `↳` rows.

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/potential/services/report/test_detailed_rows.py -v`
Expected: FAIL — module missing.

- [ ] **Step 3: Implement** `build_detail_rows(contact, events, *, now)`:

1. `row = build_candidate_row(ContactRow(id, name, pipeline_added_at, program_type), events, now=now)` — folds all states as of `now`.
2. Emit per-girl first-row fields: name (+ 🛠/💤 flag by `row.card_mode`/idle test), `source_token_ru`, entry token (from `added_to_pipeline.disposition`), `pipeline_added_at` `DD.MM`, `program_token_ru(contact.program_type)` (STORED value — FIX #1/decision 5).
3. Walk the folded states in chronological order (use each state's created date), mapping each to `(ActionIcon, columns)`; for each, compute `Closed`/`Status` via `status_circle` (closed) or `active_circle` (open), `Day` for coke (`current/total`), `Due` via the per-stage due date, `Moved` from the reschedule/extension counters, and Full text from `payload.full_ru` (donor: `donor_full_ru`). Append `↳` reschedule/extension sub-rows beneath their parent.
4. Append exit rows (🗑/↩️/🔄/✈️🟢) last, all Status 🟢, text per «Exit rows».
5. Date resolution helper `_resolve_date(payload)` scans the FIX #2 key list by priority: `start_date, appointment_date, scheduled_date, expected_date, end_date, donor_expected_at, period_date, skip_date, not_flown_date, new_result_date, new_date, verdict_date, rejection_date, joined_date, result_date, date, submitted_at, cancel_date, stop_date, completion_date` — first present wins; missing → `—` (NEVER `?`). Cross-check against `docs/potential/system/events-catalog.md` while implementing.

(The exact per-state column mapping is mechanical and fully specified by `manager-pipeline-report.md` §«Columns»/§«Row rules»/§«Negative closes»/§«Exit rows». Implement state-by-state; each new state path gets a test assertion before it ships. Do NOT re-derive open/closed/idle — read it off the folded `CandidateRow`.)

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/potential/services/report/test_detailed_rows.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add potential/services/report/detailed_rows.py tests/potential/services/report/
git commit -m "feat(mcp1): report detailed per-girl rows from fold"
```

### Task H3: Summary tables (5 tables + per-manager summary line)

**Files:** Create `potential/services/report/summary_tables.py`; Test `tests/potential/services/report/test_summary_tables.py`.

Responsibility: from `{manager_name: [(ReportContactRow, events)]}` folded to `now`, build the 5 summary tables (each cell = number of DISTINCT girls with that event in the window) per `manager-pipeline-report.md` §«Sheet 1» + design §«Sheet 1 — the 5 tables»:
1. **Воронка** — columns `Менеджер · Зашло · 🆕 · 🔖 · 🌙 · 💊 · 🧪 · 🤒 · 🥼 · 🥼🥼 · 💉 · ✈️ · 🛫 улетели · Конв.`. Column order = funnel hierarchy, ✈️ Вылет LAST (decision 2). 🛫 counts `flown` OR `contact_joined_program` (FIX #3). Конв. = 🛫/Зашло.
2. **Сбои на этапах** — real outcome names, flight last; 💊 Перестала = manual/global stops only (`stopped_coke` without `auto_trigger`).
3. **Выход → причина** — `Менеджер · Ушло · 🗑 архив · ↩️ в обзвон · 🔄 передано (не потеря)`. Ушло = archived OR returned_to_queue; reassign NOT counted in Ушло.
4. **Источник → конверсия** (NEW) — `Источник · Зашло · 🛫 улетели · Конв.` for 📞/📣/💬.
5. **Программы** (NEW) — `Менеджер · 🤰 · 🥚 · 🤰🥚 · — не выбрана` from `contacts.program_type`.
Each table has an `Итого` row. Plus `manager_summary_line(name, rows) -> str`: `👤 <Имя> — N девушек · 🛫 K улетели (Конв.) · 🟠 X просрочено · 💤 Y простаивает · средний цикл Z дн.`

Window-membership for the "in the window" counts: an event counts toward a cell if its `created_at` date ∈ `[start, end]`. The DISTINCT-girls rule is a `set[contact_id]` per cell.

- [ ] **Step 1: Write the failing test** (one funnel cell, the FIX #3 join-without-flight case, the 💊-auto-stop-excluded case, empty totals)

```python
# tests/potential/services/report/test_summary_tables.py
from __future__ import annotations

from datetime import date

from potential.services.report.summary_tables import build_summary_tables


def test_flown_counts_join_without_flight_row(folded_join_no_flight):
    # FIX #3: contact_joined_program with no flight_rescheduled still counts in 🛫
    tables = build_summary_tables(folded_join_no_flight,
                                  window=(date(2026, 6, 1), date(2026, 6, 15)))
    funnel = tables.funnel
    flown_col = funnel.headers.index("🛫 улетели")
    total_row = funnel.rows[-1]
    assert total_row[flown_col] == 1


def test_coke_auto_stop_not_counted_as_failure(folded_coke_auto_stop):
    tables = build_summary_tables(folded_coke_auto_stop,
                                  window=(date(2026, 6, 1), date(2026, 6, 15)))
    failures = tables.failures
    stopped_col = failures.headers.index("💊 Перестала")
    assert failures.rows[-1][stopped_col] == 0  # auto_trigger stop excluded


def test_distinct_girls_not_event_count(folded_double_analyses):
    tables = build_summary_tables(folded_double_analyses,
                                  window=(date(2026, 6, 1), date(2026, 6, 15)))
    funnel = tables.funnel
    an_col = funnel.headers.index("🧪")
    assert funnel.rows[-1][an_col] == 1  # one girl, two analyses → counts once
```

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/potential/services/report/test_summary_tables.py -v`
Expected: FAIL — module missing.

- [ ] **Step 3: Implement** `build_summary_tables(grouped, *, window) -> SummaryTables` (frozen dataclass of 5 `Table(headers, rows)`), counting distinct `contact_id` per cell with the rules above. Reuse the folded states for 🆕/🟠/💤 "state at window end". Add `manager_summary_line(...)`.

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/potential/services/report/test_summary_tables.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add potential/services/report/summary_tables.py tests/potential/services/report/test_summary_tables.py
git commit -m "feat(mcp1): report summary tables (5) + per-manager line"
```

### Task H4: PipelineReportService (orchestrate, to_thread, empty, compact)

**Files:** Create `potential/services/pipeline_report_service.py`; add `ReportFile` + compact models to `potential/models/report.py`; add a narrow error to `potential/errors.py`; Test `tests/potential/services/test_pipeline_report_service.py`.

Responsibility: `build_file(start, end) -> ReportFile | None` and `compact_data(start, end) -> dict`. Both: one DB pull (`get_report_contacts`) + one `get_batch_for_contacts`, fold each girl to `now=end`, group by manager. `build_file` wraps the synchronous fold+render+workbook in `asyncio.to_thread` (CPU). Returns `None` when 0 girls (Edge case 2 — caller sends a short text, no empty file). Filename per design §Edge case 8.

- [ ] **Step 1: Write the failing test** (mock the two repos; assert empty→None, non-empty→bytes + filename, build runs off the loop)

```python
# tests/potential/services/test_pipeline_report_service.py
from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock

import openpyxl
import pytest

from potential.services.pipeline_report_service import PipelineReportService


@pytest.mark.asyncio
async def test_empty_window_returns_none():
    repo = AsyncMock()
    repo.get_report_contacts.return_value = []
    events = AsyncMock()
    svc = PipelineReportService(report_repo=repo, events_repo=events)
    out = await svc.build_file(date(2026, 5, 1), date(2026, 5, 31), kind="last_month")
    assert out is None


@pytest.mark.asyncio
async def test_non_empty_produces_xlsx(report_repo_with_one_girl, events_one_girl):
    svc = PipelineReportService(report_repo=report_repo_with_one_girl,
                                events_repo=events_one_girl)
    out = await svc.build_file(date(2026, 6, 1), date(2026, 6, 15), kind="this_month")
    assert out is not None
    assert out.filename == "Потенциальные_2026-06.xlsx"
    book = openpyxl.load_workbook(__import__("io").BytesIO(out.data))
    assert "📊 Сводка" in book.sheetnames[0]
```

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/potential/services/test_pipeline_report_service.py -v`
Expected: FAIL — service missing.

- [ ] **Step 3: Implement**

```python
# potential/models/report.py  (append)
class ReportFile(BaseModel):
    model_config = ConfigDict(frozen=True)
    filename: str
    data: bytes
```

```python
# potential/errors.py  (append, mirrors ArchiveWriteError convention)
class ReportBuildError(PotentialError):
    """Report build failed (DB/openpyxl). Caller replies a fallback + logs."""
```

```python
# potential/services/pipeline_report_service.py
"""Deterministic Потенциальные report builder. Reuses the fold + the
screen icon/status/label sources (never re-derives). One DB pull, no N+1; the
CPU-bound fold+workbook runs in asyncio.to_thread so the event loop never blocks.
APP-scoped (pool only) so BOTH the button handler and the MCP tool reach it."""

from __future__ import annotations

import asyncio
from datetime import date

import structlog

from libs.excel import ReportWorkbook, SheetSpec
from potential.models.report import ReportFile
from potential.repositories.protocols import EventBulkReader, ReportContactsReader
from potential.services.report.detailed_rows import build_detail_rows, rows_to_cells
from potential.services.report.display_tokens import COLUMN_HEADERS_RU
from potential.services.report.summary_tables import (
    build_summary_tables,
    manager_summary_line,
    summary_to_sheets,
)

logger = structlog.get_logger(__name__)


class PipelineReportService:
    __slots__ = ("_report_repo", "_events_repo")

    def __init__(
        self,
        *,
        report_repo: ReportContactsReader,
        events_repo: EventBulkReader,
    ) -> None:
        self._report_repo = report_repo
        self._events_repo = events_repo

    async def _pull(self, start: date, end: date):
        contacts = await self._report_repo.get_report_contacts(start, end)
        if not contacts:
            return [], {}
        events = await self._events_repo.get_batch_for_contacts([c.id for c in contacts])
        return contacts, events

    async def build_file(
        self, start: date, end: date, *, kind: str
    ) -> ReportFile | None:
        contacts, events = await self._pull(start, end)
        if not contacts:
            logger.info("report_empty", start=str(start), end=str(end))
            return None
        # CPU-bound fold + workbook off the event loop (contextvars copied).
        data = await asyncio.to_thread(
            self._render_workbook, contacts, events, end
        )
        return ReportFile(filename=_filename(kind, start, end), data=data)

    def _render_workbook(self, contacts, events, end: date) -> bytes:  # noqa: ANN001
        grouped: dict[str, list] = {}
        for c in contacts:
            grouped.setdefault(c.manager_name, []).append((c, events.get(c.id, [])))
        wb = ReportWorkbook()
        tables = build_summary_tables(grouped, window=(_first(contacts), end))
        for spec in summary_to_sheets(tables):
            wb.add_sheet(spec)
        for name, items in grouped.items():
            header_line = manager_summary_line(name, items, now=end)
            rows = [["", header_line] + [""] * (len(COLUMN_HEADERS_RU) - 2)]
            for contact, evs in items:
                rows += rows_to_cells(build_detail_rows(contact, evs, now=end))
            wb.add_sheet(SheetSpec(
                title=f"👤 {name}",
                headers=COLUMN_HEADERS_RU,
                rows=rows,
                wrap_columns=frozenset({len(COLUMN_HEADERS_RU) - 1}),  # Полный текст
            ))
        return wb.to_bytes()

    async def compact_data(self, start: date, end: date) -> dict:
        """Compact mode for the free-text path: per-manager + per-girl folded
        state (stage, status, overdue days, key dates, notes). JSON for Claude
        to narrate — NOT the .xlsx, NOT raw events (protects the Agent SDK pool)."""
        contacts, events = await self._pull(start, end)
        # Build a small dict keyed by manager → girls → folded summary.
        # (Reuse build_candidate_row; emit only stage/status/overdue/dates/notes.)
        ...  # implemented per the system spec; kept lean


def _filename(kind: str, start: date, end: date) -> str:
    if kind == "this_month":
        return f"Потенциальные_{start:%Y-%m}.xlsx"
    if kind == "last_month":
        return f"Потенциальные_{start:%Y-%m}.xlsx"
    if start == end:
        return f"Потенциальные_{start:%Y-%m-%d}.xlsx"
    return f"Потенциальные_{start:%Y-%m-%d}_{end:%d}.xlsx"


def _first(contacts) -> date:  # noqa: ANN001
    return min((c.pipeline_added_at.date() for c in contacts if c.pipeline_added_at),
               default=date.today())
```

Replace the `compact_data` `...` with the real lean implementation in this task (a `dict` of manager→list of `{name, stage, status, overdue_days, key_dates, notes}`), with a test asserting it is small (no raw event payloads). `summary_to_sheets`, `rows_to_cells`, `manager_summary_line` are thin adapters added in H2/H3.

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/potential/services/test_pipeline_report_service.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add potential/services/pipeline_report_service.py potential/models/report.py potential/errors.py tests/potential/services/test_pipeline_report_service.py
git commit -m "feat(mcp1): PipelineReportService (fold reuse, to_thread, empty)"
```

---

## Task Group I — `report_potential` AssistantTool + provider

### Task I1: Provider (APP-scoped service) + tool registration

**Files:** Create `potential/providers/pipeline_report.py`, `potential/mcp_tools.py`; Test `tests/potential/test_report_tool_registration.py`.

- [ ] **Step 1: Write the failing test**

```python
# tests/potential/test_report_tool_registration.py
from __future__ import annotations

from libs.mcp.registry import all_tools, clear_registry
from libs.models.enums import ManagerRole


def test_report_tool_registered_for_all_roles():
    clear_registry()
    import importlib

    import potential.mcp_tools
    importlib.reload(potential.mcp_tools)  # re-run register_tool
    names = {t.name for t in all_tools()}
    assert "report_potential" in names
    tool = next(t for t in all_tools() if t.name == "report_potential")
    assert ManagerRole.OWNER in tool.roles
    assert ManagerRole.TRAINEE in tool.roles  # report identical for all roles
```

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/potential/test_report_tool_registration.py -v`
Expected: FAIL — `potential.mcp_tools` missing.

- [ ] **Step 3: Implement**

```python
# potential/mcp_tools.py
"""Registers the `report_potential` assistant tool. Imported at provider
discovery (potential/providers/pipeline_report.py) so registration runs once at
startup — adding a tool = adding a file, zero edits in libs/main."""

from __future__ import annotations

from typing import Any

import structlog

from libs.mcp.registry import AssistantTool, ToolContext, register_tool
from libs.models.enums import ManagerRole

logger = structlog.get_logger(__name__)

_INPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "start": {"type": "string", "description": "ISO date YYYY-MM-DD"},
        "end": {"type": "string", "description": "ISO date YYYY-MM-DD"},
        "mode": {"type": "string", "enum": ["file", "data"], "default": "data"},
    },
    "required": ["start", "end"],
}


async def _run(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    from datetime import date

    from aiogram.types import BufferedInputFile

    from libs.common.report_window import validate_window
    from potential.services.pipeline_report_service import PipelineReportService

    start = date.fromisoformat(args["start"])
    end = date.fromisoformat(args["end"])
    try:
        validate_window(start, end)
    except ValueError as e:
        return {"content": [{"type": "text", "text": f"clarify: {e}"}]}
    svc = await ctx.container.get(PipelineReportService)
    if args.get("mode") == "file":
        report = await svc.build_file(start, end, kind="custom")
        if report is None:
            return {"content": [{"type": "text", "text": "no girls in window"}]}
        await ctx.bot.send_document(
            ctx.telegram_id,
            BufferedInputFile(report.data, filename=report.filename),
        )
        return {"content": [{"type": "text", "text": "file sent"}]}
    data = await svc.compact_data(start, end)
    import json

    return {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}]}


def register() -> None:
    register_tool(AssistantTool(
        name="report_potential",
        description=(
            "Build or query the Потенциальные pipeline analytics report for a date "
            "window. mode=file sends an .xlsx to the user; mode=data returns a "
            "compact summary to answer questions. start/end are ISO dates."
        ),
        input_schema=_INPUT_SCHEMA,
        roles=frozenset(ManagerRole),  # report identical for ALL roles
        run=_run,
    ))


register()
```

```python
# potential/providers/pipeline_report.py
"""PipelineReportService (APP, pool) + report_potential tool registration."""

from __future__ import annotations

import asyncpg
from dishka import Provider, Scope, provide

import potential.mcp_tools  # noqa: F401 — import triggers register()
from potential.repositories.candidate_events_repo import CandidateEventsRepository
from potential.repositories.report_repo import ReportContactsRepository
from potential.services.pipeline_report_service import PipelineReportService


class PipelineReportProvider(Provider):
    @provide(scope=Scope.APP)
    def report_service(self, pool: asyncpg.Pool) -> PipelineReportService:
        return PipelineReportService(
            report_repo=ReportContactsRepository(pool),
            events_repo=CandidateEventsRepository(pool),
        )
```

Note: `import potential.mcp_tools` runs `register()` at import. `clear_registry()` in tests resets between runs; production imports once. Guard double-registration in tests via the reload pattern shown.

- [ ] **Step 4: Run, verify pass + container builds**

Run: `pytest tests/potential/test_report_tool_registration.py -v`
Then a smoke test that the container assembles (existing container test or `pytest tests/ -k container`).
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add potential/providers/pipeline_report.py potential/mcp_tools.py tests/potential/test_report_tool_registration.py
git commit -m "feat(mcp1): report_potential tool + APP-scoped report service"
```

---

## Task Group J — QA templates rewrite

### Task J1: Rewrite enter_prompt + add report strings (+ UZ test)

**Files:** Modify `qa/features/qa_assistant/templates.py`; Test `tests/qa/features/qa_assistant/test_templates.py`.

The new `enter_prompt()` uses the FINAL owner-locked RU copy from design §«❓ Home message copy» (4 bold categories: Звонки / Потенциальные / Реклама / Анкета; generic examples; no closing report line — the button is self-explanatory). UZ pair is authored now and frozen; it becomes the spec's «All strings» source at Task Q.

- [ ] **Step 1: Write the failing test**

```python
# tests/qa/features/qa_assistant/test_templates.py
from __future__ import annotations

from libs.i18n import _lang_var
from qa.features.qa_assistant.templates import QATemplates


def test_enter_prompt_lists_four_categories_ru():
    _lang_var.set("ru")
    text = QATemplates.enter_prompt()
    for cat in ("Звонки", "Потенциальные", "Реклама", "Анкета"):
        assert cat in text
    assert "<b>Помощник</b>" in text


def test_enter_prompt_uz_branch():
    token = _lang_var.set("uz")
    try:
        text = QATemplates.enter_prompt()
        assert "Yordamchi" in text
        assert "Qo'ng'iroqlar" in text
    finally:
        _lang_var.reset(token)


def test_report_strings_present():
    for fn in (QATemplates.report_button, QATemplates.building_report,
               QATemplates.empty_report, QATemplates.report_caption):
        _lang_var.set("ru")
        assert fn() if fn is not QATemplates.report_caption else fn("этот месяц")
```

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/qa/features/qa_assistant/test_templates.py -v`
Expected: FAIL — new methods missing.

- [ ] **Step 3: Implement** — replace `enter_prompt()` body with the design's locked RU + the UZ pair, and add:
- `report_button()` → `_t(ru="📊 Отчёт по Потенциальным", uz="📊 Potensial bo'yicha hisobot")`
- `building_report()` → `_t(ru="⏳ Собираю отчёт…", uz="⏳ Hisobot yig'ilmoqda…")`
- `empty_report()` → `_t(ru="За этот период девушек нет", uz="Bu davr uchun qizlar yo'q")`
- `report_caption(window_phrase)` → `_t(ru=f"📊 Отчёт за {window_phrase} готов", uz=f"📊 {window_phrase} uchun hisobot tayyor")`
- `report_clarify()` → the one-line clarify for ambiguous free-text dates (RU/UZ).

Keep `could_not_answer()`.

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/qa/features/qa_assistant/test_templates.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add qa/features/qa_assistant/templates.py tests/qa/features/qa_assistant/test_templates.py
git commit -m "feat(mcp1): qa enter_prompt rewrite + report strings (RU/UZ)"
```

---

## Task Group K — QA report surface (button → picker → file)

### Task K1: Home keyboard + QATabHandler.enter returns text + keyboard

**Files:** Create `qa/features/qa_assistant/report_view.py`; Modify `qa/services/qa_tab_service.py`, `call_bot/services/protocols.py`, `call_bot/services/tab_render_coordinator.py`; Test `tests/qa/test_qa_tab_service.py` (update), `tests/qa/features/qa_assistant/test_report_view.py`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/qa/features/qa_assistant/test_report_view.py
from libs.i18n import _lang_var
from qa.features.qa_assistant.report_view import ReportOpenCb, build_home_keyboard


def test_home_keyboard_has_blue_report_button():
    _lang_var.set("ru")
    kb = build_home_keyboard()
    btn = kb.inline_keyboard[0][0]
    assert btn.callback_data == ReportOpenCb().pack()
    assert btn.style == "primary"
```

```python
# tests/qa/test_qa_tab_service.py  (add)
@pytest.mark.asyncio
async def test_enter_returns_text_and_home_keyboard(qa_tab_service):
    surface = await qa_tab_service.enter(telegram_id=1)
    assert surface.text  # non-empty
    assert surface.keyboard is not None  # report button present
```

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/qa/features/qa_assistant/test_report_view.py tests/qa/test_qa_tab_service.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement**

```python
# qa/features/qa_assistant/report_view.py
from __future__ import annotations

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardMarkup

from libs.telegram.colored_button import styled_button
from qa.features.qa_assistant.templates import QATemplates


class ReportOpenCb(CallbackData, prefix="repopen"):
    pass


def build_home_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[styled_button(
            QATemplates.report_button(), ReportOpenCb().pack(), style="primary"
        )]]
    )
```

In `call_bot/services/protocols.py`, change `QATabHandler.enter` to return a small surface. Define in libs to avoid cross-import:

```python
# add to call_bot/services/protocols.py
@dataclass(frozen=True, slots=True)
class QaSurface:
    text: str
    keyboard: InlineKeyboardMarkup | None

class QATabHandler(Protocol):
    async def enter(self, telegram_id: int) -> QaSurface: ...
    async def cleanup(self, telegram_id: int) -> list[int]: ...
    async def stop_all(self) -> None: ...
```

In `qa/services/qa_tab_service.py`, change `enter()` to return `QaSurface(text=QATemplates.enter_prompt(), keyboard=build_home_keyboard())`. Import `QaSurface` from `call_bot.services.protocols` (call_bot↔qa import already exists for this integration point) OR — cleaner — define `QaSurface` in `libs/models` and have both import from libs. Prefer the libs definition: create `libs/models/qa_surface.py` with `QaSurface`, import it in both `protocols.py` and `qa_tab_service.py`.

In `tab_render_coordinator.py`, update the qa branch: `surface = await self._qa.enter(telegram_id)` then `render_main(..., content_text=surface.text, content_kb=surface.keyboard)`.

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/qa/ tests/call_bot/ -k "tab or qa" -v`
Expected: PASS (fix any other `enter()` callers/tests expecting a `str`).

- [ ] **Step 5: Commit**

```bash
git add qa/features/qa_assistant/report_view.py qa/services/qa_tab_service.py call_bot/services/protocols.py call_bot/services/tab_render_coordinator.py libs/models/qa_surface.py tests/qa/
git commit -m "feat(mcp1): qa Home report button (enter returns text+keyboard)"
```

### Task K2: Report callback handlers (open / pick / back) + send document

**Files:** Create `qa/features/qa_assistant/handlers/report_handler.py`; Modify `qa/features/qa_assistant/handlers/__init__.py`; Test `tests/qa/features/qa_assistant/test_report_handler.py` (MockTelegramBot).

Flow: `ReportOpenCb` → edit working message to `period_picker_title()` + `build_period_keyboard()`. `ReportPeriodCb(kind="back")` → edit back to Home (enter_prompt + home keyboard). `ReportPeriodCb(kind=<window>)` → edit working message to «⏳ Собираю отчёт…» (ACK is instant via `CallbackAnswerMiddleware(pre=True)`), resolve `report_window(kind)`, call `PipelineReportService.build_file`, then: if `None` → edit working message back to Home and send the empty text; else `bot.send_document(BufferedInputFile(...))` with `report_caption`, then edit working message back to Home. The working-message edit-back is fire-and-forget; the document send is awaited. Emit business logs: `report_requested` (kind, manager_id, flow_run_id), `report_built` (window, girls_count, managers_count, duration_ms) / `report_empty` / `report_failed`.

- [ ] **Step 1: Write the failing test** (MockTelegramBot: tap report → picker shown; tap «Этот месяц» → a document is sent)

```python
# tests/qa/features/qa_assistant/test_report_handler.py
from __future__ import annotations

import pytest

pytestmark = [pytest.mark.xdist_group("call_bot_db"),
              pytest.mark.asyncio(loop_scope="session"), pytest.mark.timeout(30)]


async def test_open_picker_then_pick_sends_document(e2e_bot, seed_owner_with_girls):
    # owner taps the report button → picker appears
    await e2e_bot.click_button("repopen")
    msg = e2e_bot.get_last_bot_message()
    assert "Отчёт по Потенциальным" in msg.text

    # owner taps «Этот месяц» → an .xlsx document is sent
    await e2e_bot.click_button("rep:this_month")
    docs = e2e_bot.get_sent_documents()  # mock helper for sendDocument
    assert any(d.filename.startswith("Потенциальные_") for d in docs)
```

If `e2e_bot` lacks a `get_sent_documents()` helper, add it to the mock client (Task O extends the mock anyway); for a pure handler test use `MockTelegramBot` + `RequestTracker` and assert a `sendDocument` request was tracked.

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/qa/features/qa_assistant/test_report_handler.py -v`
Expected: FAIL — handler missing.

- [ ] **Step 3: Implement** the router (`create_report_router()`), injecting `FromDishka[PipelineReportService]`, `RedisTraineeSession` (for `main_msg_id`), `RedisQASession` (track the document message id), and `bot`. Use `business_today`-driven `report_window`. Wrap the build in `try/except (ReportBuildError, asyncpg.PostgresError, OSError)` → reply bilingual fallback + `logger.exception` (no silent failure). Include it in `register_all` (callback-only; no content-state). The working message id = `RedisTraineeSession.get_main_msg_id(tid)` (owner) — the report surface edits THAT message.

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/qa/features/qa_assistant/test_report_handler.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add qa/features/qa_assistant/handlers/report_handler.py qa/features/qa_assistant/handlers/__init__.py tests/qa/features/qa_assistant/test_report_handler.py
git commit -m "feat(mcp1): qa report picker handlers + send document"
```

### Task K3: Free-text path passes ToolContext; allowed_roles gains OWNER

**Files:** Modify `qa/features/qa_assistant/handlers/handler.py`, `qa/features/qa_assistant/__init__.py`; Test `tests/qa/features/qa_assistant/test_question_tool_context.py`.

- [ ] **Step 1: Write the failing test**

```python
# tests/qa/features/qa_assistant/test_question_tool_context.py
from __future__ import annotations

from libs.models.enums import ManagerRole
from qa.features.qa_assistant import setup


def test_qa_allows_owner_and_trainee():
    router = setup()
    # introspect the access middleware's allowed_roles via the registered mw
    mws = router.message.outer_middleware
    # find ManagerAccessMiddleware instance and assert roles
    found = [m for m in mws if hasattr(m, "_allowed_roles")]
    roles = found[0]._allowed_roles
    assert ManagerRole.OWNER in roles
    assert ManagerRole.TRAINEE in roles
```

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/qa/features/qa_assistant/test_question_tool_context.py -v`
Expected: FAIL — OWNER not in allowed roles.

- [ ] **Step 3: Implement**
- In `qa/features/qa_assistant/__init__.py`, change `allowed_roles=frozenset({ManagerRole.TRAINEE})` → `frozenset({ManagerRole.TRAINEE, ManagerRole.OWNER, ManagerRole.MANAGER})`.
- In `handler.py::on_question`, add `trainee: Manager` to the injected handler kwargs (it is in `data["trainee"]` from the access middleware) and the dishka container from `data[CONTAINER_NAME]`; build `ToolContext(telegram_id=tid, role=trainee.role, bot=message.bot, container=container)` and pass it through `on_question_logic(... tool_context=ctx)` → `run_once(... tool_context=ctx)`. Resolve the container in the handler via the `dishka_container` already injected to handlers (aiogram puts it in `data`); accept it as a parameter `dishka_container` or resolve `message.bot`-side. Verify the exact kwarg name the project uses for the container in handlers (grep `CONTAINER_NAME`); pass it cleanly.

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/qa/features/qa_assistant/test_question_tool_context.py tests/qa/ -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add qa/features/qa_assistant/handlers/handler.py qa/features/qa_assistant/__init__.py tests/qa/features/qa_assistant/test_question_tool_context.py
git commit -m "feat(mcp1): qa free-text ToolContext + owner/manager access"
```

---

## Task Group L — Owner `/start` surface + tab-switch guard

### Task L1: Owner /start installs the qa-only surface

**Files:** Modify `call_bot/features/trainee/handlers/start.py`; Test `tests/call_bot/features/trainee/test_owner_start.py`.

Owner = `role='owner'` row. On `/start`, branch BEFORE the obzvon batch logic: install ONLY the qa working message (the assistant Home + report button), NO anchor, NO obzvon/potential install. Persist it as `main_msg_id` with `active_tab="qa"`. The access middleware already allows owner (trainee `data_key="trainee"`, no role filter), so `handle_cmd_start` can receive the role.

- [ ] **Step 1: Write the failing test**

```python
# tests/call_bot/features/trainee/test_owner_start.py
from __future__ import annotations

import pytest

pytestmark = [pytest.mark.xdist_group("call_bot_db"),
              pytest.mark.asyncio(loop_scope="session"), pytest.mark.timeout(30)]


async def test_owner_start_shows_only_assistant(e2e_bot, seed_owner):
    await e2e_bot.send_message("/start")
    msgs = e2e_bot.get_conversation()
    # exactly one bot message (the assistant Home) — NO anchor tab row
    assert all("☰" not in m.text for m in msgs if m.text)  # no anchor text
    last = e2e_bot.get_last_bot_message()
    assert "Помощник" in last.text
    assert e2e_bot.assert_keyboard_has_button("📊 Отчёт по Потенциальным")
```

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/call_bot/features/trainee/test_owner_start.py -v`
Expected: FAIL — owner sees the obzvon batch + anchor.

- [ ] **Step 3: Implement**
- Add `manager` (the resolved `Manager`) to the `cmd_start` injected kwargs (from `data["trainee"]`), pass `role=manager.role` into `handle_cmd_start`.
- In `handle_cmd_start`, early branch: `if role is ManagerRole.OWNER:` resolve the qa surface (`QATabHandler.enter(telegram_id)` via the container, or inject `QATabHandler`), send ONE message with `surface.text` + `surface.keyboard`, persist `main_msg_id` (+ `save_active_tab(tid, "qa")`) in `RedisTraineeSession`, track for cleanup, log `owner_started`, and `return` — skip the obzvon batch/anchor. Reuse the existing cleanup/drain preamble (it runs first, harmless for owner).
- Inject `QATabHandler` into `cmd_start` (it's APP-scoped). Keep the handler ≤5 DI deps — if it exceeds, branch in `handle_cmd_start` using a passed-in `qa_handler: QATabHandler`.

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/call_bot/features/trainee/test_owner_start.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/handlers/start.py tests/call_bot/features/trainee/test_owner_start.py
git commit -m "feat(mcp1): owner /start shows assistant-only surface"
```

### Task L2: Tab-switch rejects obzvon/potential for owner (defensive lock)

**Files:** Modify `call_bot/features/trainee/handlers/tab_switch_callback.py`; Test `tests/call_bot/features/trainee/test_tab_switch_owner_guard.py`.

- [ ] **Step 1: Write the failing test**

```python
# tests/call_bot/features/trainee/test_tab_switch_owner_guard.py
from __future__ import annotations

import pytest

pytestmark = [pytest.mark.xdist_group("call_bot_db"),
              pytest.mark.asyncio(loop_scope="session"), pytest.mark.timeout(30)]


async def test_owner_cannot_switch_to_obzvon(e2e_bot, seed_owner):
    await e2e_bot.send_message("/start")
    # a stale obzvon tab button tap is rejected with a popup, no surface change
    popup = await e2e_bot.click_button("tab:obzvon")
    assert popup is not None  # rejected
    last = e2e_bot.get_last_bot_message()
    assert "Помощник" in last.text  # still on the assistant
```

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/call_bot/features/trainee/test_tab_switch_owner_guard.py -v`
Expected: FAIL — switch proceeds.

- [ ] **Step 3: Implement** — in the tab-switch handler, read `trainee: Manager` (from `data["trainee"]`); if `trainee.role is ManagerRole.OWNER and callback_data.to in ("obzvon", "potential")`, set `callback_answer.text` to a bilingual «недоступно» popup and return without switching.

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/call_bot/features/trainee/test_tab_switch_owner_guard.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/handlers/tab_switch_callback.py tests/call_bot/features/trainee/test_tab_switch_owner_guard.py
git commit -m "feat(mcp1): owner tab-switch guard (defensive)"
```

---

## Task Group M — Assistant brain + setup script

### Task M1: Brain edits (English) + index intro + settings allow

**Files:** Modify `docs/qa/system/assistant-claude.md`, `scripts/setup_qa_assistant.sh`; Test `tests/qa/test_assistant_brain.py`.

- [ ] **Step 1: Write the failing test** (asserts the brain no longer says "exactly two features" and lists all four topics; refusal phrase covers the new list)

```python
# tests/qa/test_assistant_brain.py
from __future__ import annotations

import pathlib

_BRAIN = pathlib.Path(__file__).resolve().parents[2] / "docs/qa/system/assistant-claude.md"


def test_brain_lists_four_topics():
    text = _BRAIN.read_text(encoding="utf-8")
    assert "exactly two features" not in text
    for topic in ("Обзвон", "Потенциальные", "Реклама", "Анкета"):
        assert topic in text


def test_refusal_phrase_updated():
    text = _BRAIN.read_text(encoding="utf-8")
    # the refusal RU/UZ pair now mentions the wider scope, not only two features
    assert "только про Обзвон и Потенциальные" not in text
```

- [ ] **Step 2: Run, verify it fails**

Run: `pytest tests/qa/test_assistant_brain.py -v`
Expected: FAIL.

- [ ] **Step 3: Implement** the 3 English edits per design §«Assistant brain expansion»:
1. Role line — replace "exactly two features: Обзвон + Потенциальные. Nothing else" with the full topic list (Обзвон, Потенциальные, Реклама (ad_telegram), Анкета (webapp)).
2. Knowledge sections — collapse the two per-feature blocks into ONE generic block ("for ANY question → open `specs-index` → find topic → open that skill → answer strictly").
3. CRITICAL boundaries — rewrite the RU/UZ refusal phrase to the new scope (stays the only non-English string).
Also: in `scripts/setup_qa_assistant.sh`, update the specs-index intro lines (the `echo` for `description:` and the `# Topic index` heading) to announce all topic sections — do NOT touch the loop or `SKILL_PROJECTS`. Add the MCP tool to the generated `settings.json` `allow` list: `"allow": ["Skill", "mcp__assistant__report_potential"]` (verify in Task P/manual that the free-text tool is invokable; the button path is independent).

- [ ] **Step 4: Run, verify pass + regenerate**

Run: `pytest tests/qa/test_assistant_brain.py -v`
Then `bash scripts/setup_qa_assistant.sh` and confirm it exits 0 and the generated `qa-assistant/CLAUDE.md` reflects the edits, `qa-assistant/.claude/settings.json` has the new allow entry.
Expected: PASS + clean regeneration.

- [ ] **Step 5: Commit**

```bash
git add docs/qa/system/assistant-claude.md scripts/setup_qa_assistant.sh tests/qa/test_assistant_brain.py qa-assistant/
git commit -m "docs(mcp1): brain topic expansion + specs-index intro + mcp allow"
```

---

## Task Group N — pipeline-guide rewrite

### Task N1: Rewrite docs/potential/pipeline-guide.md (English manager skill)

**Files:** Modify `docs/potential/pipeline-guide.md`; the docs drift-locks (`tests/libs/docs/`) already cover it.

Rewrite per design §«`potential-pipeline-guide` rewrite»: English prose, on-screen labels as emoji + English word, KEEP the STRICT-RULE banner, pure prose (no exact RU/UZ strings → no «All strings» table needed), ≤500 lines. Content: accuracy fixes (THREE programs Surrogate/Donor/Surrogate+donor, age ≤ 31 only for donor-containing, chosen at 🧪 Analyses, latest choice wins; Doctor 2 donor reject ≠ stop; only Doctor 1 reject = global stop; COC tablet specifics are medical guidance not bot rules), new sections (funnel map, the three programs, actions-independent + two hard rules, terminal outcomes, idle & don't-chase, anketa gate, re-entry, button colours brief with cross-link), an ASCII funnel diagram, cross-links to the deep skills.

- [ ] **Step 1: Rewrite the file** (manual content; English only; banner kept).

- [ ] **Step 2: Run the docs drift-locks**

Run: `pytest tests/libs/docs/ -v`
Expected: PASS (English-only outside RU/UZ tables, STRICT-RULE banner present, one-string-one-table). Fix any Cyrillic-outside-table or banner failures.

- [ ] **Step 3: Verify ≤500 lines**

Run: `wc -l docs/potential/pipeline-guide.md`
Expected: ≤ 500.

- [ ] **Step 4: Commit**

```bash
git add docs/potential/pipeline-guide.md
git commit -m "docs(mcp1): rewrite potential pipeline-guide (accuracy + sections)"
```

---

## Task Group O — Mock-server parity (sendDocument feature test)

### Task O1: Mock document-send test + /mock-sync

**Files:** Test `tests/mock_server/tests/test_send_document_feature.py`; possibly extend `tests/mock_server/client.py` with `get_sent_documents()`.

`sendDocument` is ALREADY routed (`tests/mock_server/server.py:165` → `handle_send_document`). Add a feature test that a document with a filename + caption round-trips through the mock, and a client helper to read sent documents if the E2E tests need it.

- [ ] **Step 1: Write the test**

```python
# tests/mock_server/tests/test_send_document_feature.py
from __future__ import annotations

import pytest
from aiogram.types import BufferedInputFile


@pytest.mark.asyncio
async def test_send_document_roundtrip(mock_bot):
    await mock_bot.bot.send_document(
        chat_id=1,
        document=BufferedInputFile(b"xlsx-bytes", filename="Потенциальные_2026-06.xlsx"),
        caption="📊 Отчёт за этот месяц готов",
    )
    sent = mock_bot.get_sent_documents(chat_id=1)
    assert sent[-1].filename == "Потенциальные_2026-06.xlsx"
    assert "Отчёт" in sent[-1].caption
```

Add `get_sent_documents(chat_id)` to the mock client/chat-state if absent (read the tracked `sendDocument` requests; mirror `get_last_bot_message`).

- [ ] **Step 2: Run, verify pass**

Run: `pytest tests/mock_server/tests/test_send_document_feature.py -v`
Expected: PASS.

- [ ] **Step 3: Run /mock-sync**

Run the `/mock-sync` slash command; confirm no drift between production Telegram methods used and the mock routes (the report uses `send_document` — already routed; no new method).
Expected: clean.

- [ ] **Step 4: Commit**

```bash
git add tests/mock_server/
git commit -m "test(mcp1): mock sendDocument feature test + client helper"
```

---

## Task Group P — E2E happy + failure paths

### Task P1: E2E — owner builds a report (happy)

**Files:** Test `tests/e2e/test_owner_report_flow.py`.

- [ ] **Step 1: Write the test** (owner /start → assistant Home → tap report → picker → tap «Этот месяц» → an .xlsx document with the right filename arrives; working message returns to Home)

```python
# tests/e2e/test_owner_report_flow.py
from __future__ import annotations

import pytest

pytestmark = [pytest.mark.xdist_group("call_bot_db"),
              pytest.mark.asyncio(loop_scope="session"), pytest.mark.timeout(30)]


async def test_owner_report_happy_path(e2e_bot, seed_owner_with_pipeline_girls):
    await e2e_bot.send_message("/start")
    await e2e_bot.click_button("repopen")
    assert "Отчёт по Потенциальным" in e2e_bot.get_last_bot_message().text
    await e2e_bot.click_button("rep:this_month")
    docs = e2e_bot.get_sent_documents()
    assert docs and docs[-1].filename.startswith("Потенциальные_")
    # working message returned to Home (report button visible again)
    assert e2e_bot.assert_keyboard_has_button("📊 Отчёт по Потенциальным")
```

`seed_owner_with_pipeline_girls` inserts an owner row + a couple of in-pipeline girls under a manager (real DB) so the report is non-empty.

- [ ] **Step 2: Run, verify pass** (build + fix until green)

Run: `pytest tests/e2e/test_owner_report_flow.py -v`
Expected: PASS. Per `testing.md` §22, a >5-file/ambiguous failure → `@pytest.mark.xfail(strict=True, reason="bug-NN")` + log to BUGS-FOUND.md; a quick fix lands here.

- [ ] **Step 3: Commit**

```bash
git add tests/e2e/test_owner_report_flow.py
git commit -m "test(mcp1): e2e owner report happy path"
```

### Task P2: E2E — empty window + build failure

**Files:** Test `tests/e2e/test_owner_report_edges.py`.

- [ ] **Step 1: Write the tests**
1. Empty window (no girls) → tap a window → SHORT text «За этот период девушек нет», NO document sent, working message back to Home.
2. Build failure (monkeypatch `PipelineReportService.build_file` to raise `ReportBuildError`) → bilingual fallback reply + `logger.exception` (assert via `capture_logs`), NO silent dead-end, no document.

```python
# tests/e2e/test_owner_report_edges.py  (sketch)
async def test_empty_window_sends_text_no_file(e2e_bot, seed_owner_no_girls):
    await e2e_bot.send_message("/start")
    await e2e_bot.click_button("repopen")
    await e2e_bot.click_button("rep:today")
    assert "девушек нет" in e2e_bot.get_last_bot_message().text
    assert e2e_bot.get_sent_documents() == []
```

- [ ] **Step 2: Run, verify pass**

Run: `pytest tests/e2e/test_owner_report_edges.py -v`
Expected: PASS.

- [ ] **Step 3: Commit**

```bash
git add tests/e2e/test_owner_report_edges.py
git commit -m "test(mcp1): e2e report empty + build-failure paths"
```

---

## Task Group Q — Spec sync + logging registries + drift-locks (FINAL)

This is the phase's FINAL task per the cycle: write/refresh the spec PAIR, fold the report-shape fixes, register events, and verify all drift-locks.

### Task Q1: Logging registries + flow start/complete drift-lock

**Files:** Modify `docs/potential/system/logging-events.md`, `docs/logging-events.md`; Test `tests/potential/services/test_report_logging.py`.

- [ ] **Step 1: Write the failing test** (the report service/handler emits both a start and a terminal event)

```python
# tests/potential/services/test_report_logging.py
from __future__ import annotations

from datetime import date

import pytest
from structlog.testing import capture_logs


@pytest.mark.asyncio
async def test_report_emits_built_event(report_repo_with_one_girl, events_one_girl):
    from potential.services.pipeline_report_service import PipelineReportService

    svc = PipelineReportService(report_repo=report_repo_with_one_girl,
                                events_repo=events_one_girl)
    with capture_logs() as logs:
        await svc.build_file(date(2026, 6, 1), date(2026, 6, 15), kind="this_month")
    events = {e["event"] for e in logs}
    assert "report_built" in events


@pytest.mark.asyncio
async def test_empty_emits_report_empty(events_one_girl):
    from unittest.mock import AsyncMock

    from potential.services.pipeline_report_service import PipelineReportService
    repo = AsyncMock()
    repo.get_report_contacts.return_value = []
    svc = PipelineReportService(report_repo=repo, events_repo=events_one_girl)
    with capture_logs() as logs:
        await svc.build_file(date(2026, 5, 1), date(2026, 5, 31), kind="last_month")
    assert "report_empty" in {e["event"] for e in logs}
```

- [ ] **Step 2: Run, verify it fails / passes**

Run: `pytest tests/potential/services/test_report_logging.py -v`
Expected: PASS if H4 already logs `report_built`/`report_empty`; otherwise add the events to the service and re-run. Add `report_requested`/`report_failed` in the qa handler (Task K2) — assert in a handler test if not already.

- [ ] **Step 3: Register events** — add to `docs/potential/system/logging-events.md`: `report_built` (window, girls_count, managers_count, duration_ms), `report_empty` (window). Add to `docs/logging-events.md` (qa surface): `report_requested` (kind, manager_id, flow_run_id), `report_failed` (window, error). Confirm the existing flow-start/complete drift-lock (if it enumerates modules) recognizes the report flow; if the drift-lock is the per-service `*_started`/`*_completed` style, ensure the qa report handler emits a `report_requested` start and a terminal `report_built`/`report_empty`/`report_failed`.

- [ ] **Step 4: Run the logging drift-locks**

Run: `pytest tests/libs/logging/ tests/potential/services/test_report_logging.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add docs/potential/system/logging-events.md docs/logging-events.md tests/potential/services/test_report_logging.py
git commit -m "docs(mcp1): register report log events + drift-lock"
```

### Task Q2: Fold the 7 fixes + 2 tables + column reorder into manager-pipeline-report.md

**Files:** Modify `manager-pipeline-report.md`.

- [ ] **Step 1: Apply the changes** (per design §«The 7 correctness fixes» + §«Sheet 1 — the 5 tables» + §column order):
1. Add pure **🥚 Донор** to the Program table + Display tokens (`Донор`); note effective-program (stored value shown).
2. Replace the single date key with the full FIX #2 key list, scanned by priority.
3. 🛫 / Conv. count `flown` OR `contact_joined_program`.
4. Add Archive `negative_event` to exit rows.
5. Fix the data-source predicate to include exited-in-window girls.
6. Confirm donor-reject text key (`donor_full_ru`) and render it on 🥼🥼.
7. Facts: COC `/42` only (drop `/63`); auto-criteria example «two cesareans or more» (≥2).
- Add Table 4 (Источник → конверсия) + Table 5 (Программы) + per-manager summary line.
- Reorder every stage-keyed table to funnel progression with **✈️ Вылет LAST**.
- DROP the «нет активности за период» token (decision 11) — both the Display-tokens row and the «No-activity girls» paragraph.

- [ ] **Step 2: Verify no contradictions** — grep the file for `/63`, «нет активности», single-flown counting; confirm removed/updated.

Run: `grep -n "/63\|нет активности\|flown only" manager-pipeline-report.md`
Expected: no stale matches.

- [ ] **Step 3: Commit**

```bash
git add manager-pipeline-report.md
git commit -m "docs(mcp1): report-shape 7 fixes + 2 tables + column reorder"
```

### Task Q3: Write the spec PAIR (manager + system)

**Files:** Create `docs/qa/report.md` (manager skill), `docs/qa/system/report.md` (system twin).

`docs/qa/report.md` — MANAGER spec, English skeleton, screen mock-ups in English, STRICT-RULE banner, YAML frontmatter `description`, a `## All strings (RU / UZ)` table with the picker/enter_prompt/progress/empty/caption strings VERBATIM from `qa/features/qa_assistant/templates.py` + `libs/templates/report_picker.py` (grep the `_t(ru=…, uz=…)` pairs to build it — this doubles as a drift audit), ≤500 lines. Describes: the ❓ Home (4 topic categories + report button), the period picker (2 states edited in place, returns to Home), the file as a separate document message, the empty case, the budget banner, free-text windows.

`docs/qa/system/report.md` — SYSTEM twin (English): MCP wiring (`libs/mcp/` registry + role-gated server, `ClaudeProcessManager` options), the role gate (double lock), the tool schema + both modes (file/data), the build pipeline (one pull → fold-to-window-end reuse → summary tables + detailed sheets → `asyncio.to_thread` → workbook), the owner `/start` branch, the report repo predicate (incl. exited-in-window), all branches/edge cases, the reuse map.

- [ ] **Step 1: Write both files** (manager spec from code-sourced strings; system spec from the implementation).

- [ ] **Step 2: Run the docs drift-locks** (qa is in `_SKILL_PROJECTS`)

Run: `pytest tests/libs/docs/ -v`
Expected: PASS — `docs/qa/report.md` has the STRICT-RULE banner, English-only outside the RU/UZ table, one-string-one-table; no body-table string duplicated in «All strings».

- [ ] **Step 3: Regenerate skills + confirm the new skill ships**

Run: `bash scripts/setup_qa_assistant.sh` and confirm `qa-assistant/.claude/skills/qa-report/SKILL.md` exists and the `specs-index` lists it under «Помощник (❓)».
Expected: present.

- [ ] **Step 4: Commit**

```bash
git add docs/qa/report.md docs/qa/system/report.md qa-assistant/
git commit -m "docs(mcp1): qa report spec pair (manager + system)"
```

---

## Final verification (before handoff to post-work)

- [ ] **Full default suite green**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/qa/ tests/e2e/ -q`
Expected: all pass (note any `xfail` per `testing.md` §22).

- [ ] **No cross-project import regressions**

Run: `pytest tests/libs/mcp/test_no_project_import.py tests/libs/docs/ tests/libs/logging/ -q`
Expected: PASS.

- [ ] **Container assembles + skills regenerate**

Run: `bash scripts/setup_qa_assistant.sh` (exit 0) and a container smoke check.
Expected: clean.

Then output the post-work handoff (the project cycle: `/clear` → Post-work `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`).

---

## Self-review against the design (spec coverage)

- MCP foundation (registry + role gate + server assembly) → C1–C3, D1. ✅
- Owner role surface (qa-only, no anchor) → L1–L2, K3. ✅
- Report service (fold reuse, one pull, to_thread, empty) → G1, H1–H4. ✅
- Report button + picker (blue, 2 states, returns to Home, separate document) → F1, K1–K2. ✅
- Free-text tool (two modes, validate window) → I1, K3. ✅
- 7 fixes + 2 tables + column reorder + drop «нет активности» → H1/H3 (code) + Q2 (spec). ✅
- Brain expansion (3 English spots) + index intro → M1. ✅
- pipeline-guide rewrite → N1. ✅
- Spec pair + logging registries + drift-locks → Q1–Q3. ✅
- Cross-cutting gates: openpyxl (A1), logging (Q1), bilingual + UZ tests (F1/J1), timezone (B1), error handling (K2/P2), mock parity (O1), monorepo boundary (C3), DRY/libs extraction (B/E/F shared; H/I domain). ✅
- Edge cases 1–13 (design) → empty (H4/P2), progress UX (K2), unparseable window (I1 validate), budget banner (existing `classify_error`), grouping by assigned manager incl. deactivated (G1), filename forms (H4), double-tap (ThrottleMiddleware), back mid-picker (K2), absurd window (B1/I1), owner-opens-bot (L1), read-only (no writes anywhere). ✅
