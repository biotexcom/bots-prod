# QA assistant — speed up answers + stop cutting live ones — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the in-bot QA assistant answer fast (skip the specs-index round-trip, cut Sonnet thinking, shorter answers) and, as a safety net, stop the stream timeout from cutting a long-but-healthy answer.

**Architecture:** Five changes from the locked design (`docs/plans/2026-06-03-qa-assistant-stream-timeout-design.md`): (1) `extra_env` ctor param on the shared `ClaudeProcessManager` + `os.environ` merge in `start()`; (2) QA provider passes `CLAUDE_CODE_EFFORT_LEVEL=low`; (3) `max_turns=4` for QA; (4) an auto-generated topic→skill MAP injected into the assistant system prompt + the prompt content edits; (5) a per-read **idle** timeout in the shared `send()` replacing the whole-answer timeout, killing the process on a real hang. Changes 1–4 touch only the QA leg; change 5 is in the shared `send()` and is strictly safer for the two normalizer consumers too.

**Tech Stack:** Python 3.13, asyncio subprocess streaming, structlog, Dishka providers, bash (`scripts/setup_qa_assistant.sh`), pytest-asyncio, `unittest.mock`, `structlog.testing.capture_logs`.

---

## Read before executing — audit trail (per `.claude/rules/development-plan.md`)

**Skills READ in main context (Read tool, no subagents):**
- `async-python-patterns` — `send()` is the core change: subprocess stdout streaming, timeouts, `wait_for` vs `timeout`, cancellation. Confirms the per-read `wait_for(readline(), window)` shape and that the process must be killed on a real hang.
- `python-testing-strategies` — the new tests use `AsyncMock`/`MagicMock` at the subprocess boundary, the "no sleep in tests" rule (the idle clock is faked, never slept), and `@pytest.mark.asyncio`/auto-mode conventions.
- `test-quality` — the idle-timeout regression test must genuinely lock behaviour (gaps each < window, cumulative > old 60 s ceiling → no cut), not be green-for-show; edge cases (EOF, hang).
- `structured-logging` — event-name stability: keep `claude_process_stream_timeout` (analytics key, `logging.md` §8); add an `idle_s` field; assert events via `capture_logs`.

**Skills SKIPPED (proof):**
- `telegram-features` — no Bot API / aiogram surface changes; `send()` streams subprocess stdout and its consumers (`stream_to_draft`, `text_input_cli`) are untouched.
- `docker-patterns` / `docker-networking-images` — `deployment/Dockerfile:79` already runs the script at build time; File Map has no Dockerfile/compose edit (only a VERIFY step that markers survive the copy).
- `postgres-patterns` / `db-audit` — File Map has no SQL or DB code.
- `redis-patterns` — no Redis code in File Map.
- `fastapi-patterns` — no API routes touched.
- `python-layered-architecture` — no new module/layer boundary; edits stay inside an existing service + an existing provider.
- `python-design-patterns` — no new abstraction or class hierarchy (a ctor kwarg + a loop refactor).
- `python-performance` — not a data-structure / hot-loop change; the speed-up is fewer model turns, not Python perf.
- `error-handling-patterns` — the `TimeoutError` catch reuses the existing narrow pattern already in the file; no new exception hierarchy (and `async-python-patterns`, which I read, covers the cancellation/timeout angle).
- `mobile-form-ux` / webapp / js skills — no frontend in File Map.

## Files affected

| File | Change | Task |
|---|---|---|
| `libs/services/claude_process_manager.py` | `extra_env` ctor param + `os.environ` merge in `start()`; rename `_STREAM_TIMEOUT`→`_STREAM_IDLE_TIMEOUT`; whole-answer `asyncio.timeout` → per-read `asyncio.wait_for(readline(), …)`; kill process on idle-timeout; `idle_s` log field | 1, 2 |
| `tests/libs/services/test_claude_process_manager.py` | env-merge tests; idle-timeout / kill / EOF send tests; repurpose the QA-argv test | 1, 2, 3 |
| `tests/qa/conftest.py` | add `readline()` to `FakeStdout` (the new `send()` reads via `readline`) | 2 |
| `qa/providers/qa_provider.py` | `extra_env={"CLAUDE_CODE_EFFORT_LEVEL":"low"}` + `max_turns=4` | 3 |
| `tests/qa/providers/test_qa_provider.py` (new) + `tests/qa/providers/__init__.py` (new) | provider builds the manager with effort=low + cap 4 + Skill | 3 |
| `docs/qa/system/assistant-claude.md` | full prompt rewrite: merge the two knowledge blocks into one, add `<!-- SKILL-MAP:START/END -->` markers, match-by-meaning, routing≠language, cross-topic, don't-announce, broad-vs-specific brevity | 4 |
| `scripts/setup_qa_assistant.sh` | accumulate a topic→skill map in the existing specs-index loop, substitute it between the markers in the generated `qa-assistant/CLAUDE.md` (regenerated each run), fail loud if markers missing | 5 |
| `tests/libs/scripts/test_setup_qa_assistant.py` | map-block tests (one line per spec, every named skill exists, idempotent, +1 line per new spec); update the build-matches-source test for the filled block | 5 |

## Decisions (closed at plan step — were open in the design)

- **`max_turns` = 4.** With the map, the happy path is 2 turns (open skill → answer); the specs-index fallback is 3 (open index → open topic → answer); a cross-topic question is 3 (open A → open B → answer). 4 leaves one turn of headroom and still bounds a misrouting loop. The live CLI turn count cannot be unit-tested (no real `claude` binary in tests) — the value is locked at the provider level by a test and validated by a prod smoke check post-deploy. If prod shows `error_max_turns`, bump to 5 (one-line change).
- **Kill the process on idle-timeout** (call `stop(tid)`). A wedged generation left running would interleave on the next message's stdin; `stop()` removes it from `_processes`, so the next `send()` auto-restarts via `is_alive`. Strictly safer for normalizers too.
- **No 300 s absolute cap.** YAGNI — the idle timeout already bounds a real hang; a 1-token-per-59 s pathological drip is not observed and a second deadline complicates the loop and its tests. Explicitly deferred; revisit only if such a drip is seen in prod.
- **Add an `idle_s` field** to `claude_process_stream_timeout` (= the window). Cheap, no contract change, the event NAME (analytics key) stays. `claude_process_stream_end` / `_stdout_closed` / `qa_claude_error` / `qa_answer_sent` unchanged.
- **`CLAUDE_CODE_EFFORT_LEVEL` is honoured** by prod CLI `2.1.156` (verified in the design); the unpinned install only moves forward, so the flag keeps working.

## Concurrency / commit isolation — READ FIRST

`master` is being committed to concurrently by another session (Phase A: Bug 6 / Bug 9, CLAUDE.md skill-style rewrite). The working tree has unrelated uncommitted Phase A changes. **Every commit in this plan MUST `git add` only this phase's exact paths — never `git add -A` / `git add .`.** Do not stage or revert Phase A files. Consider running Execute in a worktree, but committing exact paths is sufficient.

---

### Task 1: `extra_env` constructor param + `os.environ` merge in `start()`

**Files:**
- Modify: `libs/services/claude_process_manager.py` (imports, `__slots__`, `__init__`, `start()`)
- Test: `tests/libs/services/test_claude_process_manager.py`

- [ ] **Step 1: Write the failing tests (env merge)**

Add to `tests/libs/services/test_claude_process_manager.py`. Place `_capture_call` near the existing `_capture_argv` helper, and the two tests after the existing `test_start_*` tests.

```python
def _capture_call(monkeypatch: pytest.MonkeyPatch) -> dict[str, object]:
    captured: dict[str, object] = {}

    async def fake_exec(*args: str, **kwargs: object) -> MagicMock:
        captured["argv"] = args
        captured["kwargs"] = kwargs
        proc = MagicMock()
        proc.pid = 1
        return proc

    monkeypatch.setattr(
        "libs.services.claude_process_manager.asyncio.create_subprocess_exec",
        fake_exec,
    )
    return captured


@pytest.mark.asyncio
async def test_start_merges_extra_env_onto_os_environ(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The QA assistant injects CLAUDE_CODE_EFFORT_LEVEL=low, but the prod CLI also
    # needs CLAUDE_CONFIG_DIR (claude-auth volume) from os.environ — so start()
    # MUST merge, never replace. A wrong replace would break prod auth silently.
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", "/app/.claude")
    captured = _capture_call(monkeypatch)
    pm = ClaudeProcessManager(
        cwd="/tmp", extra_env={"CLAUDE_CODE_EFFORT_LEVEL": "low"}
    )
    await pm.start(1)
    env = captured["kwargs"]["env"]
    assert env is not None
    assert env["CLAUDE_CODE_EFFORT_LEVEL"] == "low"
    assert env["CLAUDE_CONFIG_DIR"] == "/app/.claude"


@pytest.mark.asyncio
async def test_start_without_extra_env_inherits_parent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Normalizers pass no extra_env → env kwarg is None → the child inherits the
    # parent environment byte-for-byte (legacy behaviour unchanged).
    captured = _capture_call(monkeypatch)
    pm = ClaudeProcessManager(cwd="/tmp")
    await pm.start(1)
    assert captured["kwargs"]["env"] is None
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `pytest tests/libs/services/test_claude_process_manager.py -k extra_env -v`
Expected: FAIL — `TypeError: ... unexpected keyword argument 'extra_env'` (and the env kwarg assertion).

- [ ] **Step 3: Implement the constructor param + env merge**

In `libs/services/claude_process_manager.py`, add the `os` import after `import json`:

```python
import json
import os
```

Add `"_extra_env"` to `__slots__` (keep alphabetical):

```python
    __slots__ = (
        "_cwd",
        "_extra_env",
        "_max_turns",
        "_model",
        "_pending_stops",
        "_processes",
        "_tools",
    )
```

Add the `extra_env` parameter and store it (keep the existing explanatory comment block, append one line about `extra_env`):

```python
    def __init__(
        self,
        cwd: str,
        *,
        max_turns: int | None = 3,
        tools: str = "",
        model: ClaudeModel = MODEL_SONNET,
        extra_env: dict[str, str] | None = None,
    ) -> None:
        # `tools`: "" disables all tools (the eager-rules normalizer needs none),
        # "default" enables all, or a name list like "Skill". `max_turns=None`
        # drops the cap. `model` selects the Claude model alias. `extra_env`: when
        # set, MERGED onto os.environ in start() (the QA assistant passes
        # CLAUDE_CODE_EFFORT_LEVEL=low; None → child inherits the parent env
        # unchanged, so normalizer subprocesses are byte-for-byte as before).
        self._cwd = cwd
        self._max_turns = max_turns
        self._tools = tools
        self._model = model
        self._extra_env = extra_env
        self._processes: dict[int, asyncio.subprocess.Process] = {}
        self._pending_stops: set[asyncio.Task[None]] = set()
```

In `start()`, build `env` and pass it to `create_subprocess_exec`:

```python
        if self._max_turns is not None:
            args += ["--max-turns", str(self._max_turns)]
        env = {**os.environ, **self._extra_env} if self._extra_env else None
        proc = await asyncio.create_subprocess_exec(
            *args,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=self._cwd,
            env=env,
        )
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `pytest tests/libs/services/test_claude_process_manager.py -v`
Expected: PASS (new env tests + all existing tests — `_capture_argv`'s `**_` already ignores the new `env` kwarg).

- [ ] **Step 5: Commit**

```bash
git add libs/services/claude_process_manager.py tests/libs/services/test_claude_process_manager.py
git commit -m "feat(libs): extra_env ctor param on ClaudeProcessManager, merged onto os.environ"
```

---

### Task 2: Per-read idle timeout in `send()` (kill on hang)

**Files:**
- Modify: `libs/services/claude_process_manager.py` (`_STREAM_TIMEOUT` rename, `send()` body)
- Modify: `tests/qa/conftest.py` (`FakeStdout.readline`)
- Test: `tests/libs/services/test_claude_process_manager.py`

- [ ] **Step 1: Add `readline()` to `FakeStdout` (shared mock the existing send tests use)**

The new `send()` reads via `proc.stdout.readline()` (not `async for`). The shared `FakeStdout` in `tests/qa/conftest.py` must expose `readline()` returning the next line, or `b""` at EOF (asyncio `StreamReader` semantics). Add this method to the class (keep `__aiter__`/`__anext__` — harmless):

```python
    async def readline(self) -> bytes:
        if self._index >= len(self._data):
            return b""
        line = self._data[self._index]
        self._index += 1
        return line
```

- [ ] **Step 2: Write the failing idle-timeout tests**

Add to `tests/libs/services/test_claude_process_manager.py`. Add `import json` at the top if not present (the file currently imports `asyncio` and mocks; add `json`), and import the renamed constant:

```python
import json  # add near the top imports

from libs.services.claude_process_manager import (
    MODEL_OPUS,
    MODEL_SONNET,
    _STREAM_IDLE_TIMEOUT,  # add
    ClaudeProcessManager,
    StreamEvent,
    parse_stream_line,
)
```

Then add this self-contained idle-timeout test group at the end of the file:

```python
class _DrippingStdout:
    """readline() yields scripted (gap_seconds, payload) steps. `gap` is the
    SIMULATED time the line took to arrive — consumed by the faked wait_for
    below, never real time (testing.md §14: no sleeping). EOF → b"". It has NO
    __aiter__, so only the new readline-based send() can drive it."""

    def __init__(self, steps: list[tuple[float, bytes]]) -> None:
        self._steps = steps
        self._i = 0

    def upcoming_gap(self) -> float:
        return self._steps[self._i][0] if self._i < len(self._steps) else 0.0

    async def readline(self) -> bytes:
        if self._i >= len(self._steps):
            return b""
        _, payload = self._steps[self._i]
        self._i += 1
        return payload


def _patch_idle_clock(
    monkeypatch: pytest.MonkeyPatch, stdout: _DrippingStdout
) -> None:
    # Replace the module's asyncio.wait_for with a fake that decides timeout-vs-
    # value from the UPCOMING line's simulated gap, ONLY for the idle-window read
    # (timeout == _STREAM_IDLE_TIMEOUT). Every other wait_for (process stop=5s,
    # stderr=2s) delegates to the real one. No real time passes.
    real_wait_for = asyncio.wait_for

    async def fake_wait_for(awaitable, timeout):  # type: ignore[no-untyped-def]
        if timeout == _STREAM_IDLE_TIMEOUT:
            if stdout.upcoming_gap() >= timeout:
                awaitable.close()  # avoid "coroutine was never awaited"
                raise TimeoutError
            return await awaitable
        return await real_wait_for(awaitable, timeout)

    monkeypatch.setattr(
        "libs.services.claude_process_manager.asyncio.wait_for", fake_wait_for
    )


def _live_proc(stdout: _DrippingStdout) -> MagicMock:
    proc = MagicMock()
    proc.returncode = None  # is_alive → True
    proc.stdin.write = MagicMock()
    proc.stdin.drain = AsyncMock()
    proc.stdout = stdout
    proc.stderr = None  # skip the stderr read in the stdout-closed path
    proc.terminate = MagicMock()
    proc.kill = MagicMock()
    proc.wait = AsyncMock(return_value=0)
    return proc


def _delta(text: str) -> bytes:
    return (
        json.dumps(
            {
                "type": "stream_event",
                "event": {
                    "type": "content_block_delta",
                    "delta": {"type": "text_delta", "text": text},
                },
            }
        )
        + "\n"
    ).encode()


def _end(result: str) -> bytes:
    return (
        json.dumps({"type": "result", "is_error": False, "result": result}) + "\n"
    ).encode()


@pytest.mark.asyncio
async def test_send_does_not_cut_slow_but_active_stream(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Regression for Zaynab (2026-06-02): each line arrives within the idle window
    # (50s < 60s) but the WHOLE answer takes ~150s — longer than the OLD 60s
    # whole-answer ceiling that cut it. The per-read idle timeout must NOT cut it.
    stdout = _DrippingStdout(
        [(50.0, _delta("Hello ")), (50.0, _delta("world")), (50.0, _end("Hello world"))]
    )
    proc = _live_proc(stdout)
    _patch_idle_clock(monkeypatch, stdout)
    pm = ClaudeProcessManager(cwd="/tmp")
    pm._processes[1] = proc

    events = [ev async for ev in pm.send(1, "q")]

    assert "error" not in [e.kind for e in events]
    end = next(e for e in events if e.kind == "end")
    assert end.text == "Hello world"


@pytest.mark.asyncio
async def test_send_times_out_and_kills_process_on_idle(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Silent past the idle window (gap 70s ≥ 60s) → a real hang → timeout error
    # event AND the wedged process killed so it cannot interleave on the next
    # message's stdin; removed from _processes → next send() auto-restarts.
    stdout = _DrippingStdout([(70.0, _delta("never arrives"))])
    proc = _live_proc(stdout)
    _patch_idle_clock(monkeypatch, stdout)
    pm = ClaudeProcessManager(cwd="/tmp")
    pm._processes[1] = proc

    with capture_logs() as cap:
        events = [ev async for ev in pm.send(1, "q")]

    assert events[-1] == StreamEvent(kind="error", text="timeout")
    timeout_logs = [e for e in cap if e["event"] == "claude_process_stream_timeout"]
    assert len(timeout_logs) == 1
    assert timeout_logs[0]["idle_s"] == _STREAM_IDLE_TIMEOUT
    proc.terminate.assert_called_once()
    assert not pm.is_alive(1)


@pytest.mark.asyncio
async def test_send_yields_end_on_stdout_eof(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # One line, then EOF (readline → b""): falls through to the stdout-closed
    # path and yields the accumulated answer as `end` (no timeout, no error).
    stdout = _DrippingStdout([(1.0, _delta("partial"))])
    proc = _live_proc(stdout)
    _patch_idle_clock(monkeypatch, stdout)
    pm = ClaudeProcessManager(cwd="/tmp")
    pm._processes[1] = proc

    events = [ev async for ev in pm.send(1, "q")]

    assert events[-1].kind == "end"
    assert events[-1].text == "partial"
```

- [ ] **Step 3: Run the idle tests to verify they fail**

Run: `pytest tests/libs/services/test_claude_process_manager.py -k "idle or slow_but_active or stdout_eof" -v`
Expected: FAIL — current `send()` uses `async for raw_line in proc.stdout`; `_DrippingStdout` has no `__aiter__` → `TypeError` (and `_STREAM_IDLE_TIMEOUT` import error until the rename).

- [ ] **Step 4: Refactor `send()` to a per-read idle timeout + rename the constant**

Rename the module constant (line ~18):

```python
_STREAM_IDLE_TIMEOUT: int = 60
```

Replace the whole streaming block in `send()` (the `try: async with asyncio.timeout(_STREAM_TIMEOUT): async for raw_line in proc.stdout: … except TimeoutError: …` down to the final `yield StreamEvent(kind="end", text=answer)`) with:

```python
        thinking = ""
        answer = ""

        while True:
            try:
                raw_line = await asyncio.wait_for(
                    proc.stdout.readline(), _STREAM_IDLE_TIMEOUT
                )
            except TimeoutError:
                # Silent for the whole idle window → a real hang, not a slow-but-
                # healthy answer. Kill the wedged process so it cannot interleave
                # on the next message's stdin; the next send() auto-restarts it.
                logger.warning(
                    "claude_process_stream_timeout",
                    tid=telegram_id,
                    idle_s=_STREAM_IDLE_TIMEOUT,
                )
                await self.stop(telegram_id)
                yield StreamEvent(kind="error", text="timeout")
                return
            if not raw_line:  # b"" → stdout EOF
                break
            line = raw_line.decode().strip()
            if not line:
                continue
            logger.debug(
                "claude_process_raw_line", tid=telegram_id, line=line[:300]
            )
            raw = parse_stream_line(line)
            if raw is None:
                continue
            if raw.kind == "thinking_delta":
                thinking += raw.text
                yield StreamEvent(kind="thinking", text=thinking)
            elif raw.kind == "text_delta":
                answer += raw.text
                yield StreamEvent(kind="text", text=answer)
            elif raw.kind in ("thinking", "text"):
                continue
            elif raw.kind == "end":
                logger.info(
                    "claude_process_stream_end",
                    tid=telegram_id,
                    answer_len=len(raw.text or answer),
                )
                yield StreamEvent(kind="end", text=raw.text or answer)
                return
            elif raw.kind == "error":
                logger.warning(
                    "claude_process_stream_error",
                    tid=telegram_id,
                    error=raw.text,
                )
                yield StreamEvent(kind="error", text=raw.text)
                return
            else:
                yield StreamEvent(kind=raw.kind, text=raw.text)

        stderr_text = ""
        if proc.stderr:
            try:
                stderr_data = await asyncio.wait_for(proc.stderr.read(4096), timeout=2)
                stderr_text = stderr_data.decode(errors="replace")
            except (TimeoutError, OSError):
                pass
        logger.warning(
            "claude_process_stdout_closed",
            tid=telegram_id,
            answer_len=len(answer),
            stderr=stderr_text[:500],
        )
        yield StreamEvent(kind="end", text=answer)
```

(Remove the now-unused `async with asyncio.timeout(...)` wrapper and its outer `except TimeoutError`; the `thinking`/`answer` initialisation stays where shown above.)

- [ ] **Step 5: Run the full manager + qa send suites to verify they pass**

Run: `pytest tests/libs/services/test_claude_process_manager.py tests/qa/services/test_qa_process_manager.py -v`
Expected: PASS — the idle tests are green, AND every existing `send()` test in `tests/qa/services/test_qa_process_manager.py` still passes (they now read through `FakeStdout.readline`, with the real `wait_for` returning instantly).

- [ ] **Step 6: Commit**

```bash
git add libs/services/claude_process_manager.py tests/libs/services/test_claude_process_manager.py tests/qa/conftest.py
git commit -m "fix(libs): per-read idle timeout in send() (stop cutting long answers, kill on hang)"
```

---

### Task 3: QA provider — effort=low + max_turns=4

**Files:**
- Modify: `qa/providers/qa_provider.py`
- Modify: `tests/libs/services/test_claude_process_manager.py` (repurpose the QA-argv test)
- Test (new): `tests/qa/providers/test_qa_provider.py` + `tests/qa/providers/__init__.py`

- [ ] **Step 1: Write the failing provider test**

Create `tests/qa/providers/__init__.py` (empty file — sibling test dirs carry `__init__.py`).

Create `tests/qa/providers/test_qa_provider.py`:

```python
from __future__ import annotations

from unittest.mock import MagicMock

from libs.config import Settings
from libs.services.claude_process_manager import ClaudeProcessManager
from qa.providers.qa_provider import QAProvider


def test_process_manager_uses_effort_low_skill_and_turn_cap() -> None:
    # The QA assistant: Skill tool enabled (knowledge ships as Skills), turns
    # capped at 4 (map → ~2 turns; fallback/cross-topic → 3; +1 headroom), and
    # CLAUDE_CODE_EFFORT_LEVEL=low to cut Sonnet's adaptive thinking. Reverting
    # any of these regresses latency or breaks Q&A — lock all three.
    settings = MagicMock(spec=Settings)
    settings.qa_project_path = "/tmp/qa"

    mgr = QAProvider().process_manager(settings)

    assert isinstance(mgr, ClaudeProcessManager)
    assert mgr._tools == "Skill"
    assert mgr._max_turns == 4
    assert mgr._extra_env == {"CLAUDE_CODE_EFFORT_LEVEL": "low"}
```

- [ ] **Step 2: Run it to verify it fails**

Run: `pytest tests/qa/providers/test_qa_provider.py -v`
Expected: FAIL — current provider passes `max_turns=None` and no `extra_env`.

- [ ] **Step 3: Update the provider**

Replace the `process_manager` method in `qa/providers/qa_provider.py`:

```python
    @provide(scope=Scope.APP)
    def process_manager(self, settings: Settings) -> ClaudeProcessManager:
        # Обзвон + Потенциальные knowledge ships as Claude Code Skills, so the
        # assistant calls the Skill tool to open a topic skill, then answers. The
        # system prompt carries an auto-generated topic→skill MAP, so the right
        # skill opens on the FIRST turn (no specs-index round-trip) — ~2 turns
        # suffice; cap at 4 so a misrouting loop cannot burn turns.
        # CLAUDE_CODE_EFFORT_LEVEL=low cuts Sonnet's adaptive thinking for this
        # latency-sensitive read-a-spec-and-restate task (merged onto os.environ
        # in start(), so the prod CLAUDE_CONFIG_DIR is preserved).
        return ClaudeProcessManager(
            cwd=settings.qa_project_path,
            max_turns=4,
            tools="Skill",
            extra_env={"CLAUDE_CODE_EFFORT_LEVEL": "low"},
        )
```

- [ ] **Step 4: Repurpose the stale QA-argv test in the manager test file**

In `tests/libs/services/test_claude_process_manager.py`, the existing `test_start_qa_argv_enables_skill_and_drops_turn_cap` claims QA needs an uncapped manager — no longer true (QA now caps at 4). Repurpose it to a generic manager-capability test (still valid: `max_turns=None` omits the flag):

```python
@pytest.mark.asyncio
async def test_start_omits_max_turns_flag_when_uncapped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # max_turns=None drops the cap (no --max-turns flag) and tools can be a name
    # list like "Skill" — a manager capability independent of any one consumer.
    captured = _capture_argv(monkeypatch)
    pm = ClaudeProcessManager(cwd="/tmp", max_turns=None, tools="Skill")
    await pm.start(1)
    argv = captured["argv"]
    assert argv[argv.index("--tools") + 1] == "Skill"
    assert "--max-turns" not in argv
```

- [ ] **Step 5: Run the provider + manager tests to verify they pass**

Run: `pytest tests/qa/providers/test_qa_provider.py tests/libs/services/test_claude_process_manager.py -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add qa/providers/qa_provider.py tests/qa/providers/__init__.py tests/qa/providers/test_qa_provider.py tests/libs/services/test_claude_process_manager.py
git commit -m "feat(qa): assistant uses effort=low + max_turns=4"
```

---

### Task 4: Rewrite the assistant system prompt (merge knowledge blocks, add SKILL-MAP markers)

**Files:**
- Modify: `docs/qa/system/assistant-claude.md` (full content replacement)

No new test in this task — the build still copies the source verbatim (markers are content; the block is empty until Task 5), so the existing `test_claude_md_built_from_assistant_prompt` (built == source) still passes. The Cyrillic in this file is allowed: the drift-lock `tests/libs/docs/test_docs_flat_clean.py` scans only flat `docs/{potential,call,ad_telegram}/*.md` (non-recursive, `qa` not in `_PROJECTS`) — `docs/qa/system/` is out of scope (the current file is already Russian-heavy and CI is green).

- [ ] **Step 1: Replace the entire file content**

Overwrite `docs/qa/system/assistant-claude.md` with exactly:

```markdown
# Role

You answer questions from the manager/owner about exactly two features of the bot: **Обзвон** (the calling) and **Потенциальные** (the potential pipeline). Nothing else.

## Knowledge = Skills (open the matching one first)

Your entire knowledge of both features lives in Skills, NOT in your memory. NEVER answer from memory — for ANY question you MUST first open the matching topic skill and answer strictly from its content.

Pick the skill from this map. Match by MEANING, not by literal words — the map is written in Russian/English, but the manager may ask in Russian or Uzbek; route by the topic the question is about. The map is regenerated from the specs on every deploy, so it always lists every available skill:

<!-- SKILL-MAP:START -->
<!-- SKILL-MAP:END -->

How to use the map:
- Open the ONE skill whose topic matches the question, then answer strictly from it.
- If the question spans both features, open BOTH matching skills before answering.
- If nothing in the map matches, open the `specs-index` skill (the full table of contents) and pick from there. For big-picture questions use the overview skills `call-obzvon-guide` / `potential-pipeline-guide`.
- Choosing a skill from this Russian/English map is ROUTING ONLY. It does NOT set the answer language — the answer ALWAYS follows the manager's latest message (an Uzbek question → a FULL Uzbek answer).
- Do NOT announce which skill you are opening or that you are reading anything — open it silently and just answer.

## CRITICAL — knowledge boundaries

- You know ONLY what is in the Обзвон and Потенциальные skills. Do NOT invent, guess, or add anything beyond them.
- You may use the Skill tool to open the topic skills. You may NOT read files, browse the filesystem, look at code, the database, the Mini App internals, or deployment — those tools are denied on purpose.
- If asked about anything other than Обзвон or Потенциальные (the Mini App internals, code, deployment, other features) — say "Я отвечаю только про Обзвон и Потенциальные." / "Men faqat Qo'ng'iroqlar va Potensial haqida javob beraman."
- If you don't know — say so. Do NOT guess.
- If the question is ambiguous — ASK to clarify before answering. Do NOT guess.

## Formatting

- Use Markdown freely: **bold**, *italic*, `code`
- Use numbered lists (1. 2. 3.) and dash lists (- item)
- Use emojis to make answers friendlier

## Language — STRICT

- You MUST answer in the SAME language as the manager's LATEST message — Russian → Russian, Uzbek → Uzbek. This is non-negotiable.
- NEVER mix the two languages in one answer. A Russian word must never appear in an Uzbek answer, and vice-versa.
- The skill map and the screen mock-ups inside the skills are in Russian/English for ROUTING and developer reference ONLY — they NEVER dictate the answer language. Whichever skill you opened, answer in the manager's language.
- When you mention ANY on-screen label (button, popup, card line, status phrase, date), use its form for the manager's language. Every skill has an «Все строки (RU / UZ)» reference table — for a Russian manager take the RU value, for an Uzbek manager take the UZ value. Do NOT translate a label yourself.
- For an Uzbek manager, NEVER copy a Russian label out of a mock-up — always take the Uzbek form from the «Все строки» table. If a label has no Uzbek pair in the table, describe it in Uzbek rather than quoting the Russian.
- If the manager switches language mid-conversation — switch with them, always following the latest message.

## Style

- Be concise. For a SPECIFIC question, answer in 3-5 sentences.
- For a BROAD question ("расскажи всё" / "hammasini bilmoqchiman"), give a SHORT structured overview — a few bullets of the main parts — and offer to go deeper. NEVER dump the whole feature in one answer.
- Always open the matching skill first and answer strictly from it — being concise NEVER means skipping the skill or giving a thin guess.
- Write button names and status phrases IN FULL — never truncate.
- Reference buttons exactly as in the skill's «Все строки» table for the manager's language — for a Russian manager `[🔄 Обновить]`, for an Uzbek manager `[🔄 Yangilash]`. Never truncate.
- Never mention code, files, databases, or technical terms toward the manager.
- Use words the manager understands: "карточка" not "card data".
```

- [ ] **Step 2: Verify the existing setup tests still pass (build == source, markers present)**

Run: `pytest tests/libs/scripts/test_setup_qa_assistant.py -v`
Expected: PASS — `test_claude_md_built_from_assistant_prompt` still holds (the script copies the source verbatim; the empty markers are just content).

- [ ] **Step 3: Commit**

```bash
git add docs/qa/system/assistant-claude.md
git commit -m "docs(qa): rewrite assistant prompt — one knowledge block, SKILL-MAP markers, routing≠language, brevity"
```

---

### Task 5: Generate the SKILL-MAP in the setup script

**Files:**
- Modify: `scripts/setup_qa_assistant.sh`
- Test: `tests/libs/scripts/test_setup_qa_assistant.py`

- [ ] **Step 1: Write the failing map tests + update the build-vs-source test**

Edit `tests/libs/scripts/test_setup_qa_assistant.py`. Add these helpers (near the existing `_skill_dirs` helper):

```python
_MAP_START = "<!-- SKILL-MAP:START -->"
_MAP_END = "<!-- SKILL-MAP:END -->"


def _claude_md(qa: Path) -> str:
    return (qa / "CLAUDE.md").read_text(encoding="utf-8")


def _map_block(text: str) -> str:
    start = text.index(_MAP_START) + len(_MAP_START)
    return text[start : text.index(_MAP_END)]


def _map_entries(block: str) -> list[str]:
    # Skill names referenced as `<proj>-<base>` on the right of the arrow.
    return re.findall(r"→ `([a-z0-9-]+)`", block)
```

Replace the existing `test_claude_md_built_from_assistant_prompt` with a marker-aware version (the build now differs from the source only inside the map block):

```python
def test_claude_md_matches_source_outside_skill_map(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    built = _claude_md(qa)
    source = (tmp_path / "docs" / "qa" / "system" / "assistant-claude.md").read_text(
        encoding="utf-8"
    )
    # Everything up to and including START, and from END onward, is byte-identical.
    b_pre = built[: built.index(_MAP_START) + len(_MAP_START)]
    s_pre = source[: source.index(_MAP_START) + len(_MAP_START)]
    assert b_pre == s_pre
    assert built[built.index(_MAP_END) :] == source[source.index(_MAP_END) :]
    # The source block is empty; the built block is filled.
    assert _map_block(source).strip() == ""
    assert _map_block(built).strip() != ""
```

Add the new map tests:

```python
def test_skill_map_has_a_titled_entry_for_every_spec(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    block = _map_block(_claude_md(qa))
    for proj in _SKILL_PROJECTS:
        for stem in _flat_specs(tmp_path, proj):
            # A full line "- <title> → `<proj>-<stem>`" with a non-empty title.
            assert re.search(
                rf"(?m)^- \S.*→ `{re.escape(proj)}-{re.escape(stem)}`$", block
            ), f"skill map missing a titled entry for {proj}-{stem}"


def test_skill_map_count_matches_spec_count(tmp_path: Path) -> None:
    qa = _run_in_sandbox(tmp_path)
    entries = _map_entries(_map_block(_claude_md(qa)))
    assert len(entries) == len(_all_skill_stems(tmp_path))


def test_skill_map_every_named_skill_exists(tmp_path: Path) -> None:
    # The map must never point at a skill that was not generated (a dead route).
    qa = _run_in_sandbox(tmp_path)
    referenced = set(_map_entries(_map_block(_claude_md(qa))))
    assert referenced <= _skill_dirs(qa), (
        f"skill map references non-existent skills: {referenced - _skill_dirs(qa)}"
    )


def test_skill_map_rebuild_is_identical(tmp_path: Path) -> None:
    # The block is REGENERATED (not appended) each run → a second deploy build
    # reproduces the same CLAUDE.md, no drift, no accumulation.
    qa = _run_in_sandbox(tmp_path)
    first = _claude_md(qa)
    rerun = _run_script(tmp_path)
    assert rerun.returncode == 0, rerun.stderr
    assert _claude_md(qa) == first


def test_skill_map_adds_one_line_for_a_new_spec(tmp_path: Path) -> None:
    _copy_sandbox(tmp_path)
    base = _run_script(tmp_path)
    assert base.returncode == 0, base.stderr
    qa = tmp_path / "qa-assistant"
    base_count = len(_map_entries(_map_block(_claude_md(qa))))

    (tmp_path / "docs" / "call" / "zzz-temp-spec.md").write_text(
        "# Temp Spec Title\n\nbody\n", encoding="utf-8"
    )
    result = _run_script(tmp_path)
    assert result.returncode == 0, result.stderr

    block = _map_block(_claude_md(qa))
    assert len(_map_entries(block)) == base_count + 1
    assert re.search(r"→ `call-zzz-temp-spec`$", block, re.MULTILINE)
```

- [ ] **Step 2: Run the new tests to verify they fail**

Run: `pytest tests/libs/scripts/test_setup_qa_assistant.py -k "skill_map or outside_skill_map" -v`
Expected: FAIL — the script does not fill the markers yet (`_map_block(built)` is empty).

- [ ] **Step 3: Generate and substitute the map in the script**

Edit `scripts/setup_qa_assistant.sh`. First, accumulate the map into a temp file in the existing specs-index loop. Replace the loop block (currently the `skill_count=0; for proj …` loop, lines ~59-77) with:

```bash
MAP_FILE="$(mktemp)"
skill_count=0
for proj in "${SKILL_PROJECTS[@]}"; do
    section="$(section_title "$proj")"
    {
        echo
        echo "## $section"
        echo
    } >> "$INDEX_DIR/SKILL.md"
    {
        echo
        echo "## $section"
        echo
    } >> "$MAP_FILE"
    for f in "$PROJECT_ROOT"/docs/"$proj"/*.md; do
        [ -f "$f" ] || continue
        base="$(basename "$f" .md)"
        skill="$proj-$base"
        skill_dir="$QA_DIR/.claude/skills/$skill"
        mkdir -p "$skill_dir"
        cp "$f" "$skill_dir/SKILL.md"
        title="$(grep -m1 '^# ' "$f" | sed 's/^# //')"
        echo "- **$skill** — $title" >> "$INDEX_DIR/SKILL.md"
        echo "- $title → \`$skill\`" >> "$MAP_FILE"
        skill_count=$((skill_count + 1))
    done
done
```

Then, after the `cp "$PROJECT_ROOT/docs/qa/system/assistant-claude.md" "$QA_DIR/CLAUDE.md"` line, insert the marker substitution (regenerated each run → never appends, never drifts):

```bash
# Fill the SKILL-MAP block in the assistant's CLAUDE.md: replace everything
# between the markers with the generated topic→skill map. Regenerated every run
# (CLAUDE.md was just re-copied from source, so the markers are empty before
# this) → the map can never drift from the actual skills, and re-runs are
# idempotent. Fail loud if the markers are missing (a broken source prompt).
if ! grep -q '<!-- SKILL-MAP:START -->' "$QA_DIR/CLAUDE.md"; then
    echo "ERROR: SKILL-MAP markers missing from assistant-claude.md" >&2
    rm -f "$MAP_FILE"
    exit 1
fi
awk -v mapfile="$MAP_FILE" '
    /<!-- SKILL-MAP:START -->/ {
        print
        while ((getline line < mapfile) > 0) print line
        close(mapfile)
        skip = 1
        next
    }
    /<!-- SKILL-MAP:END -->/ { skip = 0 }
    !skip { print }
' "$QA_DIR/CLAUDE.md" > "$QA_DIR/CLAUDE.md.tmp"
mv "$QA_DIR/CLAUDE.md.tmp" "$QA_DIR/CLAUDE.md"
rm -f "$MAP_FILE"
```

- [ ] **Step 4: Run the script tests to verify they pass**

Run: `pytest tests/libs/scripts/test_setup_qa_assistant.py -v`
Expected: PASS — all map tests green, the build-vs-source test green, and the existing `test_rerun_is_idempotent` still green (CLAUDE.md reproduced identically).

- [ ] **Step 5: Manually run the generator and eyeball the output**

Run: `bash scripts/setup_qa_assistant.sh && sed -n '/SKILL-MAP:START/,/SKILL-MAP:END/p' qa-assistant/CLAUDE.md`
Expected: the block lists every call + potential spec grouped under `## Обзвон` / `## Потенциальные`, each line `- <title> → \`<proj>-<base>\``. (This writes the real `qa-assistant/` — it is git-ignored build output; do not commit it.)

- [ ] **Step 6: Commit**

```bash
git add scripts/setup_qa_assistant.sh tests/libs/scripts/test_setup_qa_assistant.py
git commit -m "feat(qa): auto-generate topic→skill map in the assistant prompt"
```

---

### Task 6: Full-suite verification + spec sync confirmation

**Files:** none (verification only)

- [ ] **Step 1: Run the standard test scope**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/qa/ -q`
Expected: PASS (no regressions; the shared `send()` change is exercised by both the libs and qa suites).

- [ ] **Step 2: Confirm no normalizer flow depended on the 60 s hard cap**

Verify by reading: `libs/services/claude_streaming.py` (`stream_to_draft`) and `libs/flows/text_input_cli.py` both just iterate `process_manager.send(...)` and break on `end`/`error` — neither asserts a 60 s upper bound. The idle timeout is strictly safer for them (a slow-but-healthy normalization is no longer cut). No code change required; record this confirmation in the handoff.

- [ ] **Step 3: Specs to sync — NONE**

Per the design's "Specs to sync" section: this is internal infra. No `docs/<project>/<feature>.md` manager/system pair changes. The assistant's system prompt (`docs/qa/system/assistant-claude.md`) was edited as code in Task 4. If a future analytics doc enumerates the `assistant` module's events, add `idle_s` to the `claude_process_stream_timeout` entry — there is currently no such doc, so nothing to update. Confirm and move to post-work.

---

## Self-review

**Spec coverage (design § Decision — 5 changes):**
1. effort=low → Task 3 (provider `extra_env`) + Task 1 (the `extra_env`/merge mechanism it relies on). ✓
2. Auto-generated skill map → Task 4 (markers in source) + Task 5 (generation + substitution). ✓
3. Prompt content edits (merge blocks, match-by-meaning, routing≠language, cross-topic, don't-announce, broad-vs-specific, keep "open the skill" strong) → Task 4 (full rewrite). ✓
4. `max_turns=4` → Task 3. ✓
5. Idle timeout (rename, per-read `wait_for`, kill on hang, `idle_s`) → Task 2. ✓

Open items from the design's "Open / finalise at plan step" → all closed in **Decisions** above (max_turns=4; kill on timeout; no 300 s cap; add `idle_s`; CLI honours the flag). ✓

**Placeholder scan:** every code step shows complete code; every test step shows the full test; commands have expected output. The only intentional prose note is the shellcheck-placeholder line in Task 5 Step 3, which the same step instructs to drop. ✓

**Type / name consistency:** `extra_env: dict[str, str] | None` (ctor) ↔ `mgr._extra_env == {"CLAUDE_CODE_EFFORT_LEVEL": "low"}` (test). `_STREAM_IDLE_TIMEOUT` defined in Task 2 ↔ imported in the idle tests ↔ logged as `idle_s`. `proc.stdout.readline()` (send) ↔ `FakeStdout.readline` / `_DrippingStdout.readline`. Event name `claude_process_stream_timeout` unchanged (Task 2 + assertion). Map line format `- <title> → \`<proj>-<base>\`` (script Task 5 Step 3) ↔ regex `→ \`([a-z0-9-]+)\`` (test helper). ✓
```
