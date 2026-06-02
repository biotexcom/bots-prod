# Opus Normalizer for Treatment + Kill-on-Terminal + Error Standard — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task (per project rule: Execute runs in main context, subagents forbidden). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Route the two treatment normalization flows (`verdict_treatment`, `treatment_prolong`) to Claude Opus while every other flow stays on Sonnet, kill the normalizer CLI process at every terminal point of a flow (fresh-start / confirm / cancel / error) so contexts never bleed between contacts, fix the stale-FSM-scratch leak on flow entry, and replace the crude 3-substring error classifier with a 6-category classifier whose severity routes serious errors to the Telegram topic and transient ones only to the user.

**Architecture:** Model selection is a constructor arg on the shared `ClaudeProcessManager` (`model="sonnet"` default), with a marker subclass `TreatmentNormalizerProcessManager(model="opus")` + its own auto-discovered APP-scope provider. The two treatment flows swap the injected type; the model-agnostic helpers in `libs/flows/text_input_cli.py` are unchanged except for kill calls. Kill-on-terminal lives at 4 central points (first input, confirm, error, cancel) — the cancel point is a new generic dialog middleware. FSM-scratch reset is centralized in the flow entry handler. The classifier returns a `(text, category, severity)` value; callers log at `error`/`warning` by severity.

**Tech Stack:** Python 3.13, aiogram 3.x, Dishka DI, structlog, pytest-asyncio + fakeredis, Claude Code CLI (`claude -p --model …`).

**INVARIANT (locked, design §3.1): only the model changes — data behaviour is untouched.** Do NOT alter supplement/overwrite merge logic, prompts, `existing_text`, `event_context`, or any service write method. The treatment edit is strictly the injected manager type. No migrations, no DB changes, no `_STREAM_TIMEOUT` change, no mock_server changes.

---

## Read before executing — audit trail (mandated by `.claude/rules/development-plan.md`)

**Skills READ in main context (why):**
- `async-python-patterns` — kill points use `stop_background` (fire-and-forget with strong-ref set + `add_done_callback`, already correct); `await stop()` on the sync first-input path; no new `create_task` without supervision. Confirms the existing pattern is sound and the new calls reuse it.
- `error-handling-patterns` — new 6-category classifier + severity routing; "log OR raise, not both"; narrow excepts; `logger.error` (serious → topic) vs `logger.warning` (transient, no topic). Drives Task 6/7/9.
- `structured-logging` — event naming (snake_case), INFO behavioural capture, level-by-severity routing, `capture_logs` test gotchas (`cache_logger_on_first_use`). Drives every logging change + the drift-lock tests.
- `python-testing-strategies` — `AsyncMock(spec=…)`, mock-at-boundary, factory/argv-capture fixtures, no-sleep. Drives all unit tests.

**Skills SKIPPED (proof):**
- `python-design-patterns` — no new hierarchy: one frozen `@dataclass` value object + one empty marker subclass that mirrors the existing `NormalizerProcessManager` (DI rule §15 pattern). No God class / strategy framework introduced.
- `python-performance` — no hot loops or data-structure choices changed; kill is one subprocess `terminate()`.
- `postgres-patterns` / `db-audit` — design §5b: "No migrations / DB changes." File Map has zero `db/` entries.
- `python-layered-architecture` — placement mirrors the existing `potential/providers/normalizer.py` (provider next to its twin) + `libs/flows`/`libs/middleware/dialog` (existing dirs). No new layer.
- `python-idioms` — modern syntax already in use in every touched file; no anti-patterns introduced.
- `fastapi-patterns` — no API routes touched.
- `docker-patterns` / `docker-networking-images` — no Docker/compose changes.
- `redis-patterns` — FSM uses the existing `RedisStorage`; no new Redis access code.
- `telegram-features` — the new middleware listens on `callback_query` and unpacks an existing `CallbackData` (`FlowStepCb`, prefix `fls`); NO new Bot API method and NO new registered update type, so `mock_server` is untouched (design §5b) and `/mock-sync` is not triggered.
- `test-quality` — deferred to the post-work `/test-quality` step; edge cases are parametrized inline here.

**Key code facts verified this session (do not re-discover):**
- `classify_error` has THREE callers, not two — `libs/flows/text_input_cli.py:189`, `:336`, AND `qa/features/qa_assistant/handlers/handler.py:53` (uses it as a `str`). Changing the return type to a value object REQUIRES updating the QA caller to `.text` in the same task (Task 6) or QA breaks. QA behaviour stays identical (same banner); QA keeps its own unconditional `logger.error` (do NOT apply severity routing to QA — out of scope).
- `qa/providers/qa_provider.py:20` builds `ClaudeProcessManager(cwd=…, max_turns=None, tools="Skill")` with NO `model` arg → default `"sonnet"`. Adding the `model` param keeps QA on Sonnet. Distinct DI type → no collision (design §7 pre-mortem confirmed).
- `potential/providers/__init__.py` auto-discovers ALL `Provider` subclasses in the package → `TreatmentNormalizerProvider` in `normalizer.py` is picked up with zero edits elsewhere.
- `tests/mock_server/e2e_harness.py` filters providers by class name (`_OVERRIDDEN_PROVIDER_CLASSES`) and provides `normalizer_pm` as `AsyncMock(spec=NormalizerProcessManager)`. The real `TreatmentNormalizerProvider` would spawn a real process in E2E unless added to the override set + given a mock (Task 3) — this MUST land before Task 4 wires the flows, or E2E goes red.
- Existing treatment handler tests (`test_treatment_prolong_flow.py`, `test_verdict_treatment_merge_s39.py`) are source-grep / `create_*_router()` structural tests — they do NOT resolve the PM from a container, so re-typing the `FromDishka[...]` annotation in Task 4 does not break them.
- `_on_entry` in `libs/flows/text_input_llm.py:149` is the single entry handler for all 21 text-input flows. Resetting `last_normalized_text` / `correction_count` / `cli_msg_ids` there fixes the leak for every flow (design §3.3).
- Logging registry lives at `docs/potential/system/logging-events.md` (NOT the flat `docs/potential/logging-events.md` the design §5a names). Update the real file.
- System spec dir already exists: `docs/potential/system/normalizer/` (5 files). Manager spec: `docs/potential/llm-normalization.md`.

---

## File structure

| File | Responsibility | Change |
|---|---|---|
| `libs/services/claude_process_manager.py` | CLI process lifecycle | `MODEL_SONNET`/`MODEL_OPUS` constants; `model` ctor arg + `_model` slot; `--model self._model`; `model` on `claude_process_started`; `reason` kwarg on `stop`/`stop_background` → emits `normalizer_process_killed` |
| `potential/providers/normalizer.py` | Normalizer DI | add `TreatmentNormalizerProcessManager` + `TreatmentNormalizerProvider(model=MODEL_OPUS)` |
| `potential/.../track_b/verdict_treatment_flow.py` | 1st-doctor treatment flow | re-type 2 injections → `TreatmentNormalizerProcessManager` |
| `potential/.../track_b/treatment_prolong_flow.py` | treatment-change flow | re-type 2 injections → `TreatmentNormalizerProcessManager` |
| `libs/flows/text_input_llm.py` | flow entry transition | `_on_entry` resets the 3 scratch keys |
| `libs/templates/claude_streaming.py` | error banners + classifier | `ClassifiedError` value object; `error_auth` + `error_credit_limit` texts; fix `error_limit` text; `classify_error` → `ClassifiedError` |
| `qa/.../qa_assistant/handlers/handler.py` | QA error banner | `classify_error(...)` → `classify_error(...).text` |
| `libs/flows/text_input_cli.py` | CLI normalization engine | kill on first input / confirm / error; `:194` append-not-overwrite; severity-routed logging; capture translation error text |
| `libs/middleware/dialog/normalizer_kill.py` | **new** generic cancel-kill middleware | on `fls:cancel`, `stop_background` each given manager type |
| `potential/.../handlers/__init__.py` | pipeline router assembly | register the cancel-kill middleware on the parent with both potential managers |
| `tests/mock_server/e2e_harness.py` | E2E container | override `TreatmentNormalizerProvider`; provide treatment mock |
| `docs/potential/llm-normalization.md` | manager spec | one sentence: treatment uses a stronger model |
| `docs/potential/system/normalizer/*` | system spec | model-per-flow, lifecycle, 4 kill points, error matrix, `_on_entry` reset, `:194` fix |
| `docs/potential/system/logging-events.md` | event registry | add `normalizer_process_killed`; update `claude_process_started`; add `category`/`severity` to error rows |

---

## Task 1: `ClaudeProcessManager` — model arg + kill event

**Files:**
- Modify: `libs/services/claude_process_manager.py`
- Test: `tests/libs/services/test_claude_process_manager.py`

- [ ] **Step 1: Write failing tests**

Append to `tests/libs/services/test_claude_process_manager.py`:

```python
from unittest.mock import AsyncMock
from structlog.testing import capture_logs
from libs.services.claude_process_manager import MODEL_OPUS, MODEL_SONNET


@pytest.mark.asyncio
async def test_start_defaults_to_sonnet_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured = _capture_argv(monkeypatch)
    pm = ClaudeProcessManager(cwd="/tmp")
    await pm.start(1)
    argv = captured["argv"]
    assert argv[argv.index("--model") + 1] == MODEL_SONNET


@pytest.mark.asyncio
async def test_start_injects_opus_model_from_constructor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured = _capture_argv(monkeypatch)
    pm = ClaudeProcessManager(cwd="/tmp", model=MODEL_OPUS)
    await pm.start(1)
    argv = captured["argv"]
    assert argv[argv.index("--model") + 1] == MODEL_OPUS


def _inject_live_process(pm: ClaudeProcessManager, tid: int) -> None:
    proc = MagicMock()
    proc.wait = AsyncMock(return_value=0)
    pm._processes[tid] = proc  # noqa: SLF001 — test injects a fake live process


@pytest.mark.asyncio
async def test_stop_with_reason_emits_killed_event() -> None:
    pm = ClaudeProcessManager(cwd="/tmp", model=MODEL_OPUS)
    _inject_live_process(pm, 7)
    with capture_logs() as cap:
        await pm.stop(7, reason="fresh_start")
    killed = [e for e in cap if e["event"] == "normalizer_process_killed"]
    assert len(killed) == 1
    assert killed[0]["tid"] == 7
    assert killed[0]["model"] == MODEL_OPUS
    assert killed[0]["reason"] == "fresh_start"


@pytest.mark.asyncio
async def test_stop_without_reason_emits_no_killed_event() -> None:
    pm = ClaudeProcessManager(cwd="/tmp")
    _inject_live_process(pm, 7)
    with capture_logs() as cap:
        await pm.stop(7)
    assert [e for e in cap if e["event"] == "normalizer_process_killed"] == []


@pytest.mark.asyncio
async def test_stop_background_forwards_reason() -> None:
    pm = ClaudeProcessManager(cwd="/tmp", model=MODEL_OPUS)
    _inject_live_process(pm, 7)
    with capture_logs() as cap:
        pm.stop_background(7, reason="cancel")
        await asyncio.gather(*pm._pending_stops)  # noqa: SLF001
    killed = [e for e in cap if e["event"] == "normalizer_process_killed"]
    assert len(killed) == 1
    assert killed[0]["reason"] == "cancel"
```

Add `import asyncio` to the test file imports if not present.

- [ ] **Step 2: Run tests, verify they fail**

Run: `pytest tests/libs/services/test_claude_process_manager.py -q`
Expected: FAIL — `ImportError: cannot import name 'MODEL_OPUS'` / `stop() got an unexpected keyword argument 'reason'`.

- [ ] **Step 3: Implement**

In `libs/services/claude_process_manager.py`, after `_STREAM_TIMEOUT: int = 60` add:

```python
MODEL_SONNET: str = "sonnet"
MODEL_OPUS: str = "opus"
```

Change `__slots__` (add `_model`):

```python
    __slots__ = (
        "_cwd",
        "_max_turns",
        "_model",
        "_pending_stops",
        "_processes",
        "_tools",
    )
```

Change `__init__` signature + body (add `model`):

```python
    def __init__(
        self,
        cwd: str,
        *,
        max_turns: int | None = 3,
        tools: str = "",
        model: str = MODEL_SONNET,
    ) -> None:
        # `tools`: "" disables all tools (the eager-rules normalizer needs none),
        # "default" enables all, or a name list like "Skill". `max_turns=None`
        # drops the cap (let the model decide when it is done) — required by the
        # QA assistant, whose Skills flow is specs-index → topic skill → answer
        # and so needs several tool-using turns. `model` selects the Claude model
        # alias (`sonnet` default; `opus` for the treatment normalizer). Defaults
        # preserve the legacy no-tools, 3-turn, sonnet behaviour for subclasses
        # that pass nothing.
        self._cwd = cwd
        self._max_turns = max_turns
        self._tools = tools
        self._model = model
        self._processes: dict[int, asyncio.subprocess.Process] = {}
        self._pending_stops: set[asyncio.Task[None]] = set()
```

In `start()`, change the model arg and the start log:

```python
            "--model",
            self._model,
```

```python
        self._processes[telegram_id] = proc
        logger.info(
            "claude_process_started",
            tid=telegram_id,
            pid=proc.pid,
            model=self._model,
        )
```

Replace `stop` (add `reason`, emit kill event after a real termination):

```python
    async def stop(self, telegram_id: int, *, reason: str | None = None) -> None:
        # `reason` (fresh_start / confirm / cancel / error) tags a deliberate
        # flow-terminal kill and emits `normalizer_process_killed`. Internal
        # callers (start/stop_all) pass nothing → only `claude_process_stopped`.
        proc = self._processes.pop(telegram_id, None)
        if proc is None:
            return
        try:
            proc.terminate()
        except ProcessLookupError:
            logger.debug("claude_process_already_dead", tid=telegram_id)
            return
        try:
            await asyncio.wait_for(proc.wait(), timeout=5)
        except TimeoutError:
            proc.kill()
        logger.info("claude_process_stopped", tid=telegram_id)
        if reason is not None:
            logger.info(
                "normalizer_process_killed",
                tid=telegram_id,
                model=self._model,
                reason=reason,
            )
```

Replace `stop_background` (forward `reason`):

```python
    def stop_background(self, telegram_id: int, *, reason: str | None = None) -> None:
        task = asyncio.create_task(
            self.stop(telegram_id, reason=reason),
            name=f"claude-stop-{telegram_id}",
        )
        self._pending_stops.add(task)
        task.add_done_callback(self._on_stop_done)
```

Leave `start()`'s internal `await self.stop(telegram_id)` and `stop_all`'s `await self.stop(tid)` unchanged (reason defaults to `None` → no kill event).

- [ ] **Step 4: Run tests, verify pass**

Run: `pytest tests/libs/services/test_claude_process_manager.py -q`
Expected: PASS (all, including the pre-existing `test_start_qa_argv_*`).

- [ ] **Step 5: Commit**

```bash
git add libs/services/claude_process_manager.py tests/libs/services/test_claude_process_manager.py
git commit -m "feat(normalizer): model arg + reason-tagged kill event on ClaudeProcessManager

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

## Task 2: `TreatmentNormalizerProcessManager` + provider (Opus)

**Files:**
- Modify: `potential/providers/normalizer.py`
- Test: `tests/potential/providers/test_normalizer_provider.py` (create)

- [ ] **Step 1: Write failing tests**

Create `tests/potential/providers/test_normalizer_provider.py`:

```python
"""TreatmentNormalizerProvider — treatment normalizer runs on Opus."""

from __future__ import annotations

from pathlib import Path

from libs.services.claude_process_manager import (
    MODEL_OPUS,
    MODEL_SONNET,
    ClaudeProcessManager,
)
from potential.providers.normalizer import (
    NormalizerProcessManager,
    TreatmentNormalizerProcessManager,
)


def test_treatment_manager_is_subclass_on_opus() -> None:
    mgr = TreatmentNormalizerProcessManager(cwd="/tmp", model=MODEL_OPUS)
    assert isinstance(mgr, ClaudeProcessManager)
    assert mgr._model == MODEL_OPUS  # noqa: SLF001


def test_plain_normalizer_stays_on_sonnet() -> None:
    mgr = NormalizerProcessManager(cwd="/tmp")
    assert mgr._model == MODEL_SONNET  # noqa: SLF001


def test_provider_constructs_treatment_manager_with_opus() -> None:
    # Source-grep: the provider must pass model=MODEL_OPUS (proves DI wiring,
    # not just that the subclass *can* take opus).
    src = Path("potential/providers/normalizer.py").read_text()
    assert "TreatmentNormalizerProcessManager(" in src
    assert "model=MODEL_OPUS" in src
    assert "class TreatmentNormalizerProvider" in src
```

- [ ] **Step 2: Run, verify fail**

Run: `pytest tests/potential/providers/test_normalizer_provider.py -q`
Expected: FAIL — `ImportError: cannot import name 'TreatmentNormalizerProcessManager'`.

- [ ] **Step 3: Implement**

Replace `potential/providers/normalizer.py` entirely:

```python
from __future__ import annotations

from collections.abc import AsyncIterator

from dishka import Provider, Scope, provide

from libs.config import Settings
from libs.services.claude_process_manager import MODEL_OPUS, ClaudeProcessManager


class NormalizerProcessManager(ClaudeProcessManager):
    """Sonnet normalizer — every flow except the two treatment flows."""

    __slots__ = ()


class TreatmentNormalizerProcessManager(ClaudeProcessManager):
    """Opus normalizer — verdict_treatment + treatment_prolong only.

    Same cwd / rules / prompt as NormalizerProcessManager; only the model
    differs (Opus abstains-when-uncertain → safer for treatment decisions).
    """

    __slots__ = ()


class NormalizerProvider(Provider):
    scope = Scope.APP

    @provide
    async def normalizer_process_manager(
        self, settings: Settings
    ) -> AsyncIterator[NormalizerProcessManager]:
        mgr = NormalizerProcessManager(
            cwd=settings.potential_normalizer_project_path,
        )
        yield mgr
        await mgr.stop_all()


class TreatmentNormalizerProvider(Provider):
    scope = Scope.APP

    @provide
    async def treatment_normalizer_process_manager(
        self, settings: Settings
    ) -> AsyncIterator[TreatmentNormalizerProcessManager]:
        mgr = TreatmentNormalizerProcessManager(
            cwd=settings.potential_normalizer_project_path,
            model=MODEL_OPUS,
        )
        yield mgr
        await mgr.stop_all()
```

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/potential/providers/test_normalizer_provider.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add potential/providers/normalizer.py tests/potential/providers/test_normalizer_provider.py
git commit -m "feat(normalizer): TreatmentNormalizerProcessManager + provider on Opus

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

## Task 3: E2E harness — override + mock the treatment manager

**Files:**
- Modify: `tests/mock_server/e2e_harness.py`
- Test: `tests/potential/scenarios/test_treatment_opus_wiring_e2e.py` (create)

This MUST land before Task 4 or E2E flows would spawn a real Opus subprocess.

- [ ] **Step 1: Write failing test**

Create `tests/potential/scenarios/test_treatment_opus_wiring_e2e.py`:

```python
"""E2E DI-wiring: treatment normalizer resolves to a distinct Opus manager mock."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from potential.providers.normalizer import (
    NormalizerProcessManager,
    TreatmentNormalizerProcessManager,
)

pytestmark = [
    pytest.mark.xdist_group("call_bot_db"),
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]


async def test_treatment_and_plain_managers_resolve_distinctly(e2e_bot) -> None:
    container = e2e_bot.dispatcher["dishka_container"]
    plain = await container.get(NormalizerProcessManager)
    treatment = await container.get(TreatmentNormalizerProcessManager)
    assert plain is not treatment
    assert isinstance(treatment, AsyncMock)
```

(`e2e_bot` is the shared fixture in `tests/potential/scenarios/conftest.py` built from `build_e2e_bot`.)

- [ ] **Step 2: Run, verify fail**

Run: `pytest tests/potential/scenarios/test_treatment_opus_wiring_e2e.py -q`
Expected: FAIL — `TreatmentNormalizerProcessManager` resolves to the real (non-mock) manager, or DI cannot find a provider for it under the filter (depending on timing). Either way, not an `AsyncMock`.

- [ ] **Step 3: Implement**

In `tests/mock_server/e2e_harness.py`:

Add to the import block (next to the existing normalizer import):

```python
from potential.providers.normalizer import (
    NormalizerProcessManager,
    TreatmentNormalizerProcessManager,
)
```

Add `"TreatmentNormalizerProvider"` to `_OVERRIDDEN_PROVIDER_CLASSES`:

```python
_OVERRIDDEN_PROVIDER_CLASSES = frozenset(
    {
        "InfraProvider",  # Settings, Pool, Bot, Redis
        "StorageProvider",  # RedisStorage / BaseStorage
        "UnitalkProvider",  # httpx.AsyncClient, UnitalkService
        "NormalizerProvider",
        "TreatmentNormalizerProvider",
    }
)
```

Add a second provide method on `E2ETestProvider`, right after `normalizer_pm`:

```python
    @provide(scope=Scope.APP)
    def treatment_normalizer_pm(self) -> TreatmentNormalizerProcessManager:
        return AsyncMock(spec=TreatmentNormalizerProcessManager)
```

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/potential/scenarios/test_treatment_opus_wiring_e2e.py -q`
Expected: PASS.

Run the broader scenario suite to confirm no E2E regressed:
Run: `pytest tests/potential/scenarios/ -q`
Expected: PASS (no new failures).

- [ ] **Step 5: Commit**

```bash
git add tests/mock_server/e2e_harness.py tests/potential/scenarios/test_treatment_opus_wiring_e2e.py
git commit -m "test(e2e): override + mock TreatmentNormalizerProvider in the harness

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

## Task 4: Wire the two treatment flows to the Opus manager

**Files:**
- Modify: `potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py`
- Modify: `potential/features/potential_pipeline/handlers/track_b/treatment_prolong_flow.py`
- Test: `tests/potential/features/potential_pipeline/handlers/track_b/test_treatment_opus_injection_driftlock.py` (create)

- [ ] **Step 1: Write failing drift-lock test (design §6 drift-lock 2)**

Create `tests/potential/features/potential_pipeline/handlers/track_b/test_treatment_opus_injection_driftlock.py`:

```python
"""Drift-lock: Opus is injected ONLY in the two treatment flows; all other
flows keep NormalizerProcessManager. Source-grep, not DI introspection."""

from __future__ import annotations

from pathlib import Path

_FLOWS_DIR = Path("potential/features/potential_pipeline/handlers")
_OPUS_TYPE = "TreatmentNormalizerProcessManager"
_TREATMENT_FILES = {
    "track_b/verdict_treatment_flow.py",
    "track_b/treatment_prolong_flow.py",
}


def test_only_treatment_flows_inject_opus_manager() -> None:
    offenders: list[str] = []
    for path in _FLOWS_DIR.rglob("*.py"):
        rel = path.relative_to(_FLOWS_DIR).as_posix()
        if _OPUS_TYPE in path.read_text() and rel not in _TREATMENT_FILES:
            offenders.append(rel)
    assert offenders == [], f"Opus manager leaked into non-treatment flows: {offenders}"


def test_both_treatment_flows_inject_opus_manager() -> None:
    for rel in _TREATMENT_FILES:
        src = (_FLOWS_DIR / rel).read_text()
        assert _OPUS_TYPE in src, f"{rel} must inject {_OPUS_TYPE}"
        # The two CLI entry points both consume the manager.
        assert src.count(f"FromDishka[{_OPUS_TYPE}]") == 2, (
            f"{rel} must inject {_OPUS_TYPE} in both stage1_input and stage1_confirm"
        )


def test_treatment_flows_do_not_use_plain_normalizer() -> None:
    for rel in _TREATMENT_FILES:
        src = (_FLOWS_DIR / rel).read_text()
        assert "FromDishka[NormalizerProcessManager]" not in src
```

- [ ] **Step 2: Run, verify fail**

Run: `pytest tests/potential/features/potential_pipeline/handlers/track_b/test_treatment_opus_injection_driftlock.py -q`
Expected: FAIL — flows still inject `NormalizerProcessManager`.

- [ ] **Step 3: Implement (both files)**

In `verdict_treatment_flow.py`:

Change the import:

```python
from potential.providers.normalizer import TreatmentNormalizerProcessManager
```

In `stage1_input` change the parameter type:

```python
        process_manager: FromDishka[TreatmentNormalizerProcessManager],
```

In `stage1_confirm` change the parameter type:

```python
        process_manager: FromDishka[TreatmentNormalizerProcessManager],
```

In `treatment_prolong_flow.py`:

Change the import:

```python
from potential.providers.normalizer import TreatmentNormalizerProcessManager
```

In `stage1_input`:

```python
        process_manager: FromDishka[TreatmentNormalizerProcessManager],
```

In `stage1_confirm`:

```python
        process_manager: FromDishka[TreatmentNormalizerProcessManager],
```

Leave the bodies (calls to `start_cli_normalization` / `handle_confirm_callback`) unchanged — they are model-agnostic.

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/potential/features/potential_pipeline/handlers/track_b/ -q`
Expected: PASS (drift-lock + existing structural treatment tests).

- [ ] **Step 5: Commit**

```bash
git add potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py potential/features/potential_pipeline/handlers/track_b/treatment_prolong_flow.py tests/potential/features/potential_pipeline/handlers/track_b/test_treatment_opus_injection_driftlock.py
git commit -m "feat(treatment): route verdict_treatment + treatment_prolong to Opus

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

## Task 5: Reset flow-scratch FSM keys on entry (§3.3)

**Files:**
- Modify: `libs/flows/text_input_llm.py`
- Test: `tests/libs/flows/test_text_input_llm.py`

- [ ] **Step 1: Write failing test**

Append to `tests/libs/flows/test_text_input_llm.py`:

```python
from unittest.mock import AsyncMock, MagicMock

from aiogram.types import Message


async def test_on_entry_resets_flow_scratch_keys(
    flow_states: type[FlowStates],
    callbacks: FlowTextCallbacks,
) -> None:
    """Entry must clear last_normalized_text / correction_count / cli_msg_ids so
    a prior cancelled flow's scratch (set_state(None) preserves data) cannot leak
    into the next flow and be mistaken for a 'correction' (design §3.3)."""
    config = _build_config(flow_states, callbacks)
    router = create_text_input_llm_router(config)
    handler = router.callback_query.handlers[0].callback

    state = AsyncMock()
    # Stale data from a previous, cancelled flow:
    state.get_data.return_value = {
        "contact_id": 100,
        "last_normalized_text": "STALE",
        "correction_count": 3,
        "cli_msg_ids": [11, 12],
    }
    state.get_state.return_value = None

    cb = AsyncMock()
    cb.from_user = MagicMock(id=42)
    cb.bot = AsyncMock()
    cb.message = MagicMock(spec=Message)
    cb.message.message_id = 500
    cb.message.message_thread_id = 0

    await handler(cb, state, callback_data=None, dishka_container=None)

    # Find the update_data call that carries the entry/reset payload.
    reset_calls = [
        c
        for c in state.update_data.await_args_list
        if "last_normalized_text" in c.kwargs
    ]
    assert len(reset_calls) == 1
    kwargs = reset_calls[0].kwargs
    assert kwargs["last_normalized_text"] == ""
    assert kwargs["correction_count"] == 0
    assert kwargs["cli_msg_ids"] == []
```

- [ ] **Step 2: Run, verify fail**

Run: `pytest tests/libs/flows/test_text_input_llm.py::test_on_entry_resets_flow_scratch_keys -q`
Expected: FAIL — no `update_data` call carries `last_normalized_text`.

- [ ] **Step 3: Implement**

In `libs/flows/text_input_llm.py`, in `_on_entry`, change the entry `update_data` call (currently sets only `entry_thread_id` + `entry_msg_id`):

```python
        await state.update_data(
            entry_thread_id=cb.message.message_thread_id or 0,
            entry_msg_id=cb.message.message_id,
            # Fresh flow → clear CLI-normalization scratch. After a cancel,
            # set_state(None) preserves FSM data; without this reset the next
            # flow's first input is mistaken for a "correction" of stale text
            # (design §3.3). Harmless for non-CLI flows (they never read these).
            last_normalized_text="",
            correction_count=0,
            cli_msg_ids=[],
        )
```

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/libs/flows/test_text_input_llm.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/flows/text_input_llm.py tests/libs/flows/test_text_input_llm.py
git commit -m "fix(flows): reset CLI scratch keys on flow entry (no cancel-leak)

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

## Task 6: 6-category error classifier + severity (§5)

**Files:**
- Modify: `libs/templates/claude_streaming.py`
- Modify: `qa/features/qa_assistant/handlers/handler.py`
- Test: `tests/libs/templates/test_claude_streaming.py` (create)

- [ ] **Step 1: Write failing tests**

Create `tests/libs/templates/test_claude_streaming.py`:

```python
"""ClaudeStreamingTemplates.classify_error — 6 categories + severity routing."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from libs.i18n import _lang_var
from libs.templates.claude_streaming import ClaudeStreamingTemplates


@pytest.fixture
def uz_lang() -> Iterator[None]:
    token = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(token)


@pytest.mark.parametrize(
    "error_text, category, severity",
    [
        ("Server overloaded", "server_overloaded", "transient"),
        ("HTTP 503", "server_overloaded", "transient"),
        ("got 529", "server_overloaded", "transient"),
        ("timeout", "timeout", "serious"),
        ("rate limited", "rate_limit", "transient"),
        ("usage limit reached", "credit_limit", "serious"),
        ("credit balance too low", "credit_limit", "serious"),
        ("authentication failed", "auth", "serious"),
        ("invalid api key", "auth", "serious"),
        ("oauth token expired", "auth", "serious"),
        ("missing credential", "auth", "serious"),
        ("segfault gibberish", "unknown", "serious"),
        ("", "unknown", "serious"),
    ],
)
def test_classify_error_categories_and_severity(
    error_text: str, category: str, severity: str
) -> None:
    result = ClaudeStreamingTemplates.classify_error(error_text)
    assert result.category == category
    assert result.severity == severity
    assert result.text  # non-empty banner


def test_usage_limit_resolves_to_credit_not_rate() -> None:
    # Order: #4 (credit/usage limit) is checked before #3 (rate/limit).
    result = ClaudeStreamingTemplates.classify_error("usage limit")
    assert result.category == "credit_limit"


def test_classify_error_uz_branch(uz_lang: None) -> None:
    _ = uz_lang
    auth = ClaudeStreamingTemplates.classify_error("auth error")
    assert "urinib" in auth.text or "xabar" in auth.text  # Uzbek banner


def test_rate_limit_text_says_later_not_15_minutes() -> None:
    # Design §5: #3 drops the arbitrary "15 минут" → "позже".
    result = ClaudeStreamingTemplates.classify_error("rate limited")
    assert "15" not in result.text
```

- [ ] **Step 2: Run, verify fail**

Run: `pytest tests/libs/templates/test_claude_streaming.py -q`
Expected: FAIL — `classify_error` returns `str` (`.category` AttributeError).

- [ ] **Step 3: Implement**

Replace `libs/templates/claude_streaming.py` entirely:

```python
"""Shared Claude streaming templates — errors and status."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from libs.i18n import _t

type ErrorCategory = Literal[
    "server_overloaded",
    "timeout",
    "rate_limit",
    "credit_limit",
    "auth",
    "unknown",
]
type ErrorSeverity = Literal["transient", "serious"]


@dataclass(frozen=True, slots=True)
class ClassifiedError:
    """Result of classifying a Claude-process error.

    `severity` drives routing: transient → logger.warning (banner only, NO
    error topic); serious → logger.error (→ Telegram error topic).
    """

    text: str
    category: ErrorCategory
    severity: ErrorSeverity


@dataclass(frozen=True, slots=True)
class ClaudeStreamingTemplates:
    @staticmethod
    def error_server() -> str:
        return _t(
            ru="⚠️ Сервер временно недоступен.\nПопробуйте через пару минут.",
            uz=(
                "⚠️ Server vaqtincha ishlamayapti.\n"
                "Bir necha daqiqadan keyin urinib ko'ring."
            ),
        )

    @staticmethod
    def error_timeout() -> str:
        return _t(
            ru="⚠️ Claude не ответил.\nПопробуйте ещё раз.",
            uz="⚠️ Claude javob bermadi.\nQaytadan urinib ko'ring.",
        )

    @staticmethod
    def error_limit() -> str:
        return _t(
            ru="⚠️ Лимит запросов исчерпан.\nПопробуйте позже.",
            uz="⚠️ So'rovlar limiti tugadi.\nKeyinroq urinib ko'ring.",
        )

    @staticmethod
    def error_credit_limit() -> str:
        return _t(
            ru="⚠️ Дневной лимит исчерпан.\nСообщите разработчику.",
            uz="⚠️ Kunlik limit tugadi.\nDasturchiga xabar bering.",
        )

    @staticmethod
    def error_auth() -> str:
        return _t(
            ru="⚠️ Сбой доступа.\nСообщите разработчику.",
            uz="⚠️ Kirishda xatolik.\nDasturchiga xabar bering.",
        )

    @staticmethod
    def classify_error(error_text: str) -> ClassifiedError:
        # Order matters — substrings overlap (design §5). #5 auth → #4 credit/
        # usage limit → #1 overloaded → #2 timeout → #3 rate/limit → else #6.
        low = error_text.lower()
        if any(s in low for s in ("auth", "credential", "api key", "oauth")):
            return ClassifiedError(
                ClaudeStreamingTemplates.error_auth(), "auth", "serious"
            )
        if "credit" in low or "usage limit" in low:
            return ClassifiedError(
                ClaudeStreamingTemplates.error_credit_limit(),
                "credit_limit",
                "serious",
            )
        if "overloaded" in low or "503" in low or "529" in low:
            return ClassifiedError(
                ClaudeStreamingTemplates.error_server(),
                "server_overloaded",
                "transient",
            )
        if "timeout" in low:
            return ClassifiedError(
                ClaudeStreamingTemplates.error_timeout(), "timeout", "serious"
            )
        if "rate" in low or "limit" in low:
            return ClassifiedError(
                ClaudeStreamingTemplates.error_limit(), "rate_limit", "transient"
            )
        return ClassifiedError(
            ClaudeStreamingTemplates.error_server(), "unknown", "serious"
        )

    @staticmethod
    def thinking_prefix() -> str:
        return "🤔 "

    @staticmethod
    def retry_message(attempt_info: str) -> str:
        return _t(
            ru=f"⏳ Повторная попытка ({attempt_info}), подождите...",
            uz=f"⏳ Qayta urinish ({attempt_info}), kuting...",
        )

    @staticmethod
    def compacting_message() -> str:
        return _t(
            ru="🔄 Контекст сжимается, подождите...",
            uz="🔄 Kontekst siqilmoqda, kuting...",
        )
```

Update the QA caller `qa/features/qa_assistant/handlers/handler.py:53` — append `.text` (QA banner identical; QA keeps its own unconditional ERROR log, no severity routing):

```python
        final_text = ClaudeStreamingTemplates.classify_error(error_text).text
```

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/libs/templates/test_claude_streaming.py tests/qa/ -q`
Expected: PASS (QA tests still green with `.text`).

- [ ] **Step 5: Commit**

```bash
git add libs/templates/claude_streaming.py qa/features/qa_assistant/handlers/handler.py tests/libs/templates/test_claude_streaming.py
git commit -m "feat(normalizer): 6-category error classifier with severity routing

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

## Task 7: CLI lifecycle — kills #1/#2/#3 + cleanup append + severity logging

**Files:**
- Modify: `libs/flows/text_input_cli.py`
- Test: `tests/libs/flows/test_text_input_cli.py`

- [ ] **Step 1: Write failing tests**

Append to `tests/libs/flows/test_text_input_cli.py`:

```python
from unittest.mock import patch

import pytest
from structlog.testing import capture_logs

from libs.flows.text_input_cli import start_cli_normalization


class TestKillOnFirstInput:
    async def test_first_input_kills_stale_process(self) -> None:
        msg = AsyncMock()
        msg.from_user = MagicMock(id=42)
        msg.text = "Доксициклин 14 дней"
        msg.message_id = 10
        state = AsyncMock()
        state.get_data.return_value = {"contact_id": 100}  # no last_normalized_text
        state.get_state.return_value = "VerdictTreatmentSG:waiting_input"
        bot = AsyncMock()
        pm = AsyncMock()
        with patch(
            "libs.flows.text_input_cli.fire_and_forget_stream"
        ):
            await start_cli_normalization(
                msg, state, bot, pm, event_context="ctx"
            )
        pm.stop.assert_awaited_once()
        assert pm.stop.await_args.kwargs.get("reason") == "fresh_start"

    async def test_correction_does_not_kill(self) -> None:
        msg = AsyncMock()
        msg.from_user = MagicMock(id=42)
        msg.text = "сделай короче"
        msg.message_id = 11
        state = AsyncMock()
        state.get_data.return_value = {
            "contact_id": 100,
            "last_normalized_text": "Доксициклин 14 дней.",
            "correction_count": 0,
        }
        state.get_state.return_value = "VerdictTreatmentSG:waiting_input"
        bot = AsyncMock()
        pm = AsyncMock()
        pm.is_alive.return_value = True
        with patch("libs.flows.text_input_cli.fire_and_forget_stream"):
            await start_cli_normalization(
                msg, state, bot, pm, event_context="ctx"
            )
        pm.stop.assert_not_awaited()


class TestNormalizationErrorBranch:
    async def _run_error(self, error_text: str) -> tuple[AsyncMock, AsyncMock, list]:
        import libs.flows.text_input_cli as mod

        state = AsyncMock()
        state.get_state.return_value = "VerdictTreatmentSG:waiting_llm_review"
        bot = AsyncMock()
        err = MagicMock()
        err.message_id = 999
        bot.send_message.return_value = err
        pm = AsyncMock()
        with (
            patch.object(
                mod, "stream_to_draft", new=AsyncMock(return_value=("", error_text))
            ),
            capture_logs() as cap,
        ):
            await mod._normalization_task(
                42, bot, pm, state, prompt="p", entity_id=100, cli_msg_ids=[1, 2]
            )
        return state, pm, cap

    async def test_error_appends_banner_keeps_input(self) -> None:
        # Fix :194 — banner id is APPENDED; original input ids survive so Cancel
        # later removes them too.
        state, pm, _ = await self._run_error("overloaded")
        saved = state.update_data.await_args.kwargs["cli_msg_ids"]
        assert saved == [1, 2, 999]

    async def test_error_kills_process(self) -> None:
        _, pm, _ = await self._run_error("overloaded")
        pm.stop_background.assert_called_once()
        assert pm.stop_background.call_args.kwargs.get("reason") == "error"

    async def test_transient_error_logs_warning_not_error(self) -> None:
        _, _, cap = await self._run_error("overloaded")  # transient
        evts = [e for e in cap if e["event"] == "normalizer_claude_error"]
        assert len(evts) == 1
        assert evts[0]["log_level"] == "warning"
        assert evts[0]["severity"] == "transient"

    async def test_serious_error_logs_error(self) -> None:
        _, _, cap = await self._run_error("timeout")  # serious
        evts = [e for e in cap if e["event"] == "normalizer_claude_error"]
        assert evts[0]["log_level"] == "error"
        assert evts[0]["severity"] == "serious"


class TestKillOnConfirm:
    async def test_confirm_success_kills_process(self) -> None:
        async def fake_send(tid: int, prompt: str):
            yield StreamEvent(kind="end", text="Uzbek")

        cb = AsyncMock()
        cb.from_user = MagicMock(id=42)
        state = AsyncMock()
        state.get_data.return_value = {
            "contact_id": 100,
            "cli_msg_ids": [1, 2],
            "last_normalized_text": "Текст.",
            "cli_start_time": 1000.0,
            "correction_count": 0,
            "entry_msg_id": 50,
        }
        bot = AsyncMock()
        pm = AsyncMock()
        pm.send = fake_send
        result = await handle_confirm_callback(cb, state, bot, pm)
        assert result is not None
        pm.stop_background.assert_called_once()
        assert pm.stop_background.call_args.kwargs.get("reason") == "confirm"
```

- [ ] **Step 2: Run, verify fail**

Run: `pytest tests/libs/flows/test_text_input_cli.py -q`
Expected: FAIL — `pm.stop` not awaited on first input; `cli_msg_ids` overwritten to `[999]`; no `reason` kwarg; `normalizer_claude_error` has no `severity`.

- [ ] **Step 3: Implement**

In `libs/flows/text_input_cli.py`:

(a) Update the `ClaudeStreamingTemplates` import line to also bring the value object is NOT needed — the classifier is accessed via the class. Keep the existing import:

```python
from libs.templates.claude_streaming import ClaudeStreamingTemplates
```

(b) In `start_cli_normalization`, restructure the prompt-branch block (currently `if last_normalized: … elif existing_text: … else: …`) so the non-correction path kills first:

```python
    if last_normalized:
        correction_count += 1
        if not process_manager.is_alive(tid):
            prompt = (
                f"КОНТЕКСТ: {event_context}\n"
                f"Предыдущий текст: {last_normalized}.\n"
                f"Менеджер просит: {raw_text}"
            )
        else:
            prompt = raw_text
    else:
        # First input of this flow → kill any stale warm process so the new
        # normalization starts from a clean session (no context bleed between
        # contacts, design §3.2.1). send() inside the task auto-starts fresh.
        await process_manager.stop(tid, reason="fresh_start")
        if existing_text:
            prompt = (
                f"ДЕЙСТВИЕ: дополнение лечения\n"
                f"ТЕКУЩЕЕ ЛЕЧЕНИЕ: {existing_text}\n"
                f"НОВЫЙ ВВОД: {raw_text}"
            )
        else:
            prompt = f"КОНТЕКСТ: {event_context}\nВВОД: {raw_text}"
```

(c) In `_normalization_task`, replace the error branch (the `if error_text or not final_text:` block). New body:

```python
    if error_text or not final_text:
        # Classify → route by severity (design §5): serious → logger.error
        # (→ Telegram error topic); transient → logger.warning (banner only).
        classified = ClaudeStreamingTemplates.classify_error(error_text or "")
        log = logger.error if classified.severity == "serious" else logger.warning
        log(
            "normalizer_claude_error",
            tid=tid,
            error=error_text or "empty_response",
            category=classified.category,
            severity=classified.severity,
        )
        # Kill the failed process so the next attempt starts from a clean session.
        process_manager.stop_background(tid, reason="error")
        cancel_btn = styled_button(
            FlowPrompts.flow_cancel_label(),
            FlowStepCb(step=FlowStepAction.CANCEL).pack(),
            style="primary",
        )
        err_msg = await bot.send_message(
            chat_id=tid,
            text=classified.text,
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[cancel_btn]],
            ),
        )
        # Fix :194 — APPEND the banner id (keep the manager's original input ids)
        # so a later Cancel removes the input too (design §3.4).
        cli_msg_ids.append(err_msg.message_id)
        await state.update_data(cli_msg_ids=cli_msg_ids)
        return
```

(d) In `handle_confirm_callback`, capture the translation error text and route by severity. Change the streaming loop's error branch and the post-loop handling.

Replace the `final_uz = ""` / `translate_error = False` init + loop + the `if translate_error:` block as follows.

Init:

```python
    final_uz = ""
    translate_error_text: str | None = None
```

Loop error branch (inside `async for event …`):

```python
            elif event.kind == "error":
                translate_error_text = event.text
                break
```

(Remove the inline `logger.error("normalizer_translation_error", …)` from the loop — it moves below so it can carry category/severity.)

After the `finally:` block, replace `if translate_error:` with:

```python
    if translate_error_text is not None:
        classified = ClaudeStreamingTemplates.classify_error(translate_error_text)
        log = logger.error if classified.severity == "serious" else logger.warning
        log(
            "normalizer_translation_error",
            tid=tid,
            contact_id=entity_id,
            error=translate_error_text,
            category=classified.category,
            severity=classified.severity,
        )
        process_manager.stop_background(tid, reason="error")
        with contextlib.suppress(TelegramBadRequest):
            if cli_msg_ids:
                await bot.delete_messages(tid, cli_msg_ids)
        cancel_btn = styled_button(
            FlowPrompts.flow_cancel_label(),
            FlowStepCb(step=FlowStepAction.CANCEL).pack(),
            style="primary",
        )
        err_msg = await bot.send_message(
            chat_id=tid,
            text=classified.text,
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[cancel_btn]],
            ),
        )
        # Old messages were already deleted above → overwrite is correct here
        # (design §3.4: the :341 path is NOT changed to append).
        await state.update_data(cli_msg_ids=[err_msg.message_id])
        return None
```

(e) Add the confirm-success kill at the very end of `handle_confirm_callback`, immediately before `return CliSaveContext(...)`:

```python
    # Kill ONLY now — both full_ru (normalization) and full_uz (translation) are
    # produced and captured in the returned context; the remaining steps
    # (calendar + DB write) use no LLM (design §3.2.2).
    process_manager.stop_background(tid, reason="confirm")

    entry_msg_id = int(data.get("entry_msg_id", 0))
    return CliSaveContext(
        ...
    )
```

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/libs/flows/test_text_input_cli.py -q`
Expected: PASS (new + all pre-existing, including the translation-error and draft-blank tests). Note the pre-existing `test_translation_error_shows_error_message` still passes: `pm.send` yields `error="timeout"` → `translate_error_text="timeout"` → banner + `cli_msg_ids=[999]` + returns `None`.

- [ ] **Step 5: Commit**

```bash
git add libs/flows/text_input_cli.py tests/libs/flows/test_text_input_cli.py
git commit -m "feat(normalizer): kill on terminal points + append error banner + severity logs

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

## Task 8: Generic cancel-kill middleware + registration

**Files:**
- Create: `libs/middleware/dialog/normalizer_kill.py`
- Modify: `potential/features/potential_pipeline/handlers/__init__.py`
- Test: `tests/libs/middleware/test_normalizer_kill.py` (create)

- [ ] **Step 1: Write failing test**

Create `tests/libs/middleware/test_normalizer_kill.py`:

```python
"""NormalizerKillMiddleware — kill normalizer processes on fls:cancel."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.middleware.dialog.normalizer_kill import NormalizerKillMiddleware
from libs.services.claude_process_manager import ClaudeProcessManager


class _ManagerA(ClaudeProcessManager):
    __slots__ = ()


class _ManagerB(ClaudeProcessManager):
    __slots__ = ()


def _make_cb(data: str, tid: int = 42) -> MagicMock:
    cb = MagicMock()
    cb.data = data
    cb.from_user = MagicMock(id=tid)
    return cb


async def test_cancel_kills_all_given_manager_types() -> None:
    mgr_a = MagicMock(spec=_ManagerA)
    mgr_b = MagicMock(spec=_ManagerB)
    container = AsyncMock()
    container.get.side_effect = lambda t: {_ManagerA: mgr_a, _ManagerB: mgr_b}[t]
    mw = NormalizerKillMiddleware((_ManagerA, _ManagerB))
    handler = AsyncMock(return_value="handled")
    cb = _make_cb(FlowStepCb(step=FlowStepAction.CANCEL).pack())

    result = await mw(handler, cb, {"dishka_container": container})

    assert result == "handled"
    mgr_a.stop_background.assert_called_once_with(42, reason="cancel")
    mgr_b.stop_background.assert_called_once_with(42, reason="cancel")
    handler.assert_awaited_once()


async def test_non_cancel_callback_is_untouched() -> None:
    mgr_a = MagicMock(spec=_ManagerA)
    container = AsyncMock()
    container.get.return_value = mgr_a
    mw = NormalizerKillMiddleware((_ManagerA,))
    handler = AsyncMock(return_value="handled")
    cb = _make_cb(FlowStepCb(step=FlowStepAction.CONFIRM).pack())

    await mw(handler, cb, {"dishka_container": container})

    mgr_a.stop_background.assert_not_called()


async def test_unrelated_prefix_is_untouched() -> None:
    mgr_a = MagicMock(spec=_ManagerA)
    container = AsyncMock()
    container.get.return_value = mgr_a
    mw = NormalizerKillMiddleware((_ManagerA,))
    handler = AsyncMock(return_value="handled")
    cb = _make_cb("other:thing")

    await mw(handler, cb, {"dishka_container": container})

    mgr_a.stop_background.assert_not_called()


async def test_no_container_does_not_crash() -> None:
    mw = NormalizerKillMiddleware((_ManagerA,))
    handler = AsyncMock(return_value="handled")
    cb = _make_cb(FlowStepCb(step=FlowStepAction.CANCEL).pack())

    result = await mw(handler, cb, {})  # no dishka_container

    assert result == "handled"
```

- [ ] **Step 2: Run, verify fail**

Run: `pytest tests/libs/middleware/test_normalizer_kill.py -q`
Expected: FAIL — module `libs.middleware.dialog.normalizer_kill` does not exist.

- [ ] **Step 3: Implement**

Create `libs/middleware/dialog/normalizer_kill.py`:

```python
"""Generic cancel-kill middleware — terminate normalizer CLI processes on cancel.

When a trainee cancels any LLM-normalization flow (`fls:cancel`), the warm
Claude process must die so it cannot bleed one contact's context into the next
flow (design §3.2.4). The middleware is GENERIC: it is constructed with the
tuple of `ClaudeProcessManager` subtypes to stop and resolves each from
`data["dishka_container"]` at call time, so any project (qa, future) can reuse
it with its own manager set. `stop_background` on a non-existent process is a
no-op, and `events_isolation` guarantees a trainee is in at most one flow, so at
most one of the given managers is actually alive.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, TelegramObject

from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.services.claude_process_manager import ClaudeProcessManager

logger = structlog.get_logger(__name__)


class NormalizerKillMiddleware(BaseMiddleware):
    __slots__ = ("_manager_types",)

    def __init__(
        self, manager_types: tuple[type[ClaudeProcessManager], ...]
    ) -> None:
        self._manager_types = manager_types
        super().__init__()

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if isinstance(event, CallbackQuery) and self._is_cancel(event.data):
            container = data.get("dishka_container")
            if container is not None and event.from_user is not None:
                tid = event.from_user.id
                for manager_type in self._manager_types:
                    manager = await container.get(manager_type)
                    manager.stop_background(tid, reason="cancel")
                logger.info("normalizer_cancel_kill", tid=tid)
        return await handler(event, data)

    @staticmethod
    def _is_cancel(callback_data: str | None) -> bool:
        if not callback_data or not callback_data.startswith("fls:"):
            return False
        try:
            unpacked = FlowStepCb.unpack(callback_data)
        except (TypeError, ValueError):
            return False
        return unpacked.step is FlowStepAction.CANCEL
```

In `potential/features/potential_pipeline/handlers/__init__.py`, add imports near the top (with the other `potential...normalizer` / middleware imports):

```python
from libs.middleware.dialog.normalizer_kill import NormalizerKillMiddleware
from potential.providers.normalizer import (
    NormalizerProcessManager,
    TreatmentNormalizerProcessManager,
)
```

In `register_all`, register the middleware on the parent BEFORE including sub-routers (add right after the `if content_mw is not None:` block, before the `@parent.callback_query(...)` on_edit handler):

```python
    parent.callback_query.middleware(
        NormalizerKillMiddleware(
            (NormalizerProcessManager, TreatmentNormalizerProcessManager)
        )
    )
```

- [ ] **Step 4: Run, verify pass**

Run: `pytest tests/libs/middleware/test_normalizer_kill.py -q`
Expected: PASS.

Run the pipeline handler + scenario suites to confirm registration didn't break routing:
Run: `pytest tests/potential/ -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/middleware/dialog/normalizer_kill.py potential/features/potential_pipeline/handlers/__init__.py tests/libs/middleware/test_normalizer_kill.py
git commit -m "feat(normalizer): generic cancel-kill middleware for both managers

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

## Task 9: Drift-locks — severity→topic routing + all four kill reasons

**Files:**
- Test: `tests/libs/flows/test_normalizer_lifecycle_driftlock.py` (create)

This consolidates design §6 drift-lock 1 (severity → topic) + the kill-point log assertion (all four `reason` values appear in the codebase, wired at their call sites).

- [ ] **Step 1: Write the drift-lock tests**

Create `tests/libs/flows/test_normalizer_lifecycle_driftlock.py`:

```python
"""Drift-locks for the normalizer lifecycle + error-severity routing.

1. Each error category maps to the documented severity (the routing contract).
2. The CLI engine routes serious → logger.error, transient → logger.warning.
3. All four kill reasons (fresh_start/confirm/cancel/error) are wired at a
   call site (regression guard against silently dropping a kill point)."""

from __future__ import annotations

from pathlib import Path

import pytest

from libs.templates.claude_streaming import ClaudeStreamingTemplates

_CLI_SRC = Path("libs/flows/text_input_cli.py").read_text()
_MW_SRC = Path("libs/middleware/dialog/normalizer_kill.py").read_text()


@pytest.mark.parametrize(
    "error_text, expected_severity",
    [
        ("overloaded", "transient"),  # #1
        ("timeout", "serious"),  # #2
        ("rate limited", "transient"),  # #3
        ("usage limit", "serious"),  # #4
        ("auth failed", "serious"),  # #5
        ("garbage", "serious"),  # #6
    ],
)
def test_severity_contract(error_text: str, expected_severity: str) -> None:
    assert ClaudeStreamingTemplates.classify_error(error_text).severity == (
        expected_severity
    )


def test_cli_routes_log_level_by_severity() -> None:
    # The CLI engine must pick logger.error vs logger.warning by severity, not
    # hardcode one level (would send transient noise to the error topic, or hide
    # serious failures from it).
    assert 'logger.error if classified.severity == "serious" else logger.warning' in (
        _CLI_SRC
    )


def test_all_four_kill_reasons_are_wired() -> None:
    assert 'reason="fresh_start"' in _CLI_SRC
    assert 'reason="confirm"' in _CLI_SRC
    assert 'reason="error"' in _CLI_SRC  # appears in both error branches
    assert _CLI_SRC.count('reason="error"') == 2
    assert 'reason="cancel"' in _MW_SRC
```

- [ ] **Step 2: Run, verify pass (no new production code)**

Run: `pytest tests/libs/flows/test_normalizer_lifecycle_driftlock.py -q`
Expected: PASS (Tasks 6–8 already implemented the wiring). If any assertion fails, the corresponding wiring regressed — fix the source, do not weaken the test.

- [ ] **Step 3: Commit**

```bash
git add tests/libs/flows/test_normalizer_lifecycle_driftlock.py
git commit -m "test(normalizer): drift-lock severity routing + four kill reasons

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

## Task 10 (FINAL): Sync the spec pair + logging registry

Per `CLAUDE.md` § SPEC SYNC and `.claude/rules/development-plan.md`, the final Execute task refreshes the manager spec (clean prose, no technical detail) and the system spec (all technical detail) to match shipped code 100%. No code/variable/DB names in the manager spec.

**Files:**
- Modify: `docs/potential/llm-normalization.md` (manager spec)
- Modify/Create under `docs/potential/system/normalizer/` (system spec)
- Modify: `docs/potential/system/logging-events.md` (event registry)

- [ ] **Step 1: Manager spec — one clean sentence**

In `docs/potential/llm-normalization.md`, add (in the relevant section describing normalization quality, no model/file names):

```markdown
> Записи о решениях врача по лечению обрабатываются усиленной моделью: выше точность, ответ может приходить чуть дольше. / Shifokorning davolash bo'yicha qarorlari kuchaytirilgan model bilan qayta ishlanadi: aniqligi yuqori, javob biroz uzoqroq kelishi mumkin.
```

- [ ] **Step 2: System spec — technical reference**

In `docs/potential/system/normalizer/` add a section (e.g. in `potential-normalizer-tracks.md` or a new `potential-normalizer-lifecycle.md`) documenting precisely:
- **Model per flow:** Opus (alias `opus`, latest) for `verdict_treatment` + `treatment_prolong`; Sonnet for all other flows and for QA. Data behaviour (supplement vs overwrite, prompts, `event_context`) is identical — only the model differs.
- **"1 flow = 1 session" lifecycle + 4 kill points:** fresh_start (first input of a flow, in `start_cli_normalization`), confirm (end of `handle_confirm_callback`, after `full_ru`+`full_uz` captured), error (both error branches), cancel (generic `NormalizerKillMiddleware` on `fls:cancel`, kills both potential managers). Corrections within a flow keep the process warm.
- **`_on_entry` scratch reset:** `last_normalized_text` / `correction_count` / `cli_msg_ids` cleared on entry to prevent cancel-leak.
- **`cli_msg_ids` on normalization error:** banner id APPENDED (input preserved); on translation error the old messages are deleted first, then the banner replaces them.
- **Error matrix (category → detect substrings → RU/UZ text → severity → topic):** the 6 rows from design §5, with classifier order #5→#4→#1→#2→#3→#6.

- [ ] **Step 3: Logging registry**

In `docs/potential/system/logging-events.md`, in the "Normalizer" table:
- Add row: `| `normalizer_process_killed` | INFO | `libs.services.claude_process_manager` | `tid`, `model` (`sonnet`\|`opus`), `reason` (`fresh_start`\|`confirm`\|`cancel`\|`error`) |`
- Add row: `| `claude_process_started` | INFO | `libs.services.claude_process_manager` | `tid`, `pid`, `model` |`
- Update the `normalizer_claude_error` and `normalizer_translation_error` rows to add `category` (#1–#6 name) + `severity` (`transient`\|`serious`), and note the level is now severity-routed (serious→ERROR→topic; transient→WARNING, no topic).
- Optionally add `normalizer_cancel_kill` (INFO, `libs.middleware.dialog.normalizer_kill`, `tid`).

- [ ] **Step 4: Verify the specs match shipped behaviour**

Re-read each changed source file against the system spec; fix any drift. The manager spec must contain NO model name, file name, variable, or DB column.

- [ ] **Step 5: Commit**

```bash
git add docs/potential/llm-normalization.md docs/potential/system/normalizer/ docs/potential/system/logging-events.md
git commit -m "docs(normalizer): sync manager + system spec for Opus treatment + lifecycle

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

## Final verification (before handoff to post-work)

- [ ] Run the default scoped suite:

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: PASS, no new failures.

- [ ] Confirm no production `bot.<method>` / update-type was added (mock_server untouched): the only new middleware listens on an existing update type (`callback_query`) and calls no Bot API method → `/mock-sync` not required.

- [ ] Phase completion: this phase has no row in the `.claude/rules/development-plan.md` backlog (it is not listed there), so no backlog row to delete. If a row is later added, delete it here.

---

## Self-review (spec coverage)

- **§2.1 Opus for two flows only** → Tasks 1 (model arg), 2 (Opus subclass+provider), 4 (wiring) + drift-lock.
- **§2.2 `opus` alias** → `MODEL_OPUS = "opus"` (Task 1/2), argv test.
- **§2.3 Uzbek translation on Opus** → automatic: `handle_confirm_callback` uses the injected (Opus) manager for translation; no code change needed beyond Task 4.
- **§2.4 kill-on-terminal both managers** → Task 7 (fresh/confirm/error via injected manager) + Task 8 (cancel kills both).
- **§2.5 timeout untouched** → `_STREAM_TIMEOUT` not changed (explicitly out of scope).
- **§2.6 normal cancel untouched** → flow `stage1_cancel`/`stage2_cancel` bodies unchanged; only the new middleware adds the kill.
- **§2.7 only serious errors reach topic** → Task 6 (severity) + Task 7 (level routing) + Task 9 (drift-lock).
- **§3.1 DI split** → Tasks 1, 2, 4.
- **§3.2 4 kill points** → Tasks 7, 8.
- **§3.3 `_on_entry` reset** → Task 5.
- **§3.4 cleanup append + classifier+severity** → Tasks 6, 7.
- **§5 error matrix (6 categories, order)** → Task 6 + Task 9 parametrized.
- **§5a logging** → `model` on start (Task 1), `normalizer_process_killed` (Task 1), `category`/`severity` on error events (Task 7), registry (Task 10).
- **§5b NOT in scope** → no migration/mock/timeout/data-behaviour changes anywhere in this plan.
- **§6 tests** → every listed test present (manager argv+kill, cli first-input/confirm/error/correction, `_on_entry`, classifier+UZ, middleware, e2e wiring, drift-locks 1+2, kill-point reasons).
- **§9 spec pair** → Task 10.

Coverage gap check: none. QA cross-caller (out-of-design) handled in Task 6.
