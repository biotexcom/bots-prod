# Claude CLI rework — process-per-question + Opus 4.8 + Redis-memory + one message + idle-timeout — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Subagents are FORBIDDEN in Execute (`.claude/rules/development-plan.md`).

**Goal:** Kill the Claude-CLI wedge (#3187 stdin-hang + vanishing answer + permanent "busy" stub) by spawning a fresh `claude -p` per question, keeping conversation memory in Redis, replacing the streaming draft with one formatted message + a waiting animation, adding a 120 s per-read idle-timeout, moving all normalization to Opus 4.8, and splitting the shared engine (`libs/`) from the normalizer feature (`potential/`).

**Architecture:** The shared engine in `libs/services/` (process manager + a renamed `claude_runner`) stays consumed by all three surfaces (QA assistant + Sonnet/Opus normalizers). Each question = one short-lived process: spawn → read stdout to completion → exit, so no second stdin write (the #3187 trigger) and a self-healing lock (the process lifetime == the request). Conversation history lives in Redis (QA `(q,a)` pairs) / FSM data (normalizer chronology + a "current text" anchor) and is fed into each fresh prompt — no `--resume`, no disk sessions. The normalizer flow + its kill-middleware move out of `libs/` into `potential/` (libs must never import `potential`); the streaming/template modules are renamed (`claude_streaming`→`claude_runner`, `templates/claude_streaming`→`claude_banners`).

**Tech Stack:** Python 3.13, aiogram 3.x (editMessageText animation, send_message), asyncio (per-read `wait_for`, fire-and-forget `dict[tid, Task]`, `aclosing`), Dishka DI, redis.asyncio + fakeredis, structlog, pytest-asyncio + MockTelegramBot.

---

## Read before executing — skill audit trail (MANDATORY)

Skills READ in main context (why):
- **async-python-patterns** — the core of this phase: per-read idle deadline, fire-and-forget task tracked as `dict[tid, Task]` + `add_done_callback`, `aclosing()` on the `send()` async generator so its `finally` (process reap) runs on cancel, re-raise `CancelledError`, animation-cancel-before-delete ordering. Note: the skill prefers `asyncio.timeout()` over `wait_for()`; the design deliberately uses **per-read `wait_for(readline(), 120)`** as the sliding idle window — both are correct, we follow the design (each readline gets its own fresh deadline; clearer than `timeout().reschedule()`).
- **redis-patterns** — QA history store: String holding JSON list of `{q,a}` pairs with a 7-day TTL (`setex`), cap-trim by whole pairs, `unlink` on clear. Local-Redis convention (`.claude/rules/error-handling.md` §4) → NO `@stamina.retry` (matches the existing `RedisQASession`); fakeredis function-scoped fixtures.
- **structured-logging** — every dead-end logged (the root of the permanent stub was a SILENT early-return); snake_case stable event names; severity routing via `classify_error`; PII-in-log-fields is the project override (`logging.md` §2); `idle_s` field on the timeout event.
- **mock-telegram-server** — verified `editMessageText` is fully supported & stateful (`bot.get_edited_messages()`); `send_message`/`delete_message` supported. The animation uses `editMessageText` on a placeholder → **mock-parity already satisfied, no new mock method needed** (`/mock-sync` is a verify step). The old `sendMessageDraft` mock route stays harmlessly unused.
- **python-testing-strategies** — AsyncMock(spec=…) at boundaries; faked idle-timeout constant (no real sleep, `testing.md` §14); per-read timeout proven by (a) a multi-line stream completing under a tiny patched window and (b) a hanging readline firing the timeout.
- **python-layered-architecture** — the move's whole point: `libs/` MUST NOT import `potential/`. `FlowStepCb`/`FlowStepAction` STAY in `libs/flows/text_input_llm.py` (used by `libs/flows/date_picker.py`+`preconfirm.py`); only `text_input_cli.py` + `normalizer_kill.py` move to `potential/`. Verified there is NO import (only docstring mentions) from `text_input_llm`→`text_input_cli`, so no cycle.

Skills SKIPPED (proof):
- **postgres-patterns / db-audit** — File Map has ZERO SQL / migrations (memory is Redis + FSM data).
- **fastapi-patterns** — no API routes touched (webhook/Mini-App untouched).
- **docker-patterns / docker-networking** — Dockerfile/compose unchanged; deploy notes are a VERIFY step only (claude-auth volume + `CLAUDE_CONFIG_DIR` already present).
- **telegram-features (deep)** — consulted only for the editMessageText flood ceiling: ~1 edit/s/message is safe, **1.5 s cadence has margin**; no new Bot-API surface, no FSM/keyboard redesign.
- **error-handling-patterns (deep)** — covered inline by `.claude/rules/error-handling.md` already in context (banner severity, narrow except, no silent dead-end).

---

## File map (what each file is responsible for after the phase)

| File | Responsibility after the phase |
|---|---|
| `libs/services/claude_process_manager.py` | process-per-question `send()`; per-read `_STREAM_IDLE_TIMEOUT=120`; reap-in-`finally`; `model` honoured; `parse_stream_line` unchanged |
| `libs/services/claude_runner.py` (renamed from `claude_streaming.py`) | `run_once()` (placeholder + animation via editMessageText + return `(text, error)`); `_pending: dict[int, Task]`; `fire_and_forget_stream`/`cancel_pending`/`drain_pending_streams`; `leave_claude_surface()` |
| `libs/templates/claude_banners.py` (renamed from `templates/claude_streaming.py`) | shared infra banners + `classify_error`; `retry_message`/`compacting_message`; `thinking_prefix` DELETED; class `ClaudeStreamingTemplates`→`ClaudeBannerTemplates` |
| `libs/templates/waiting_phrases.py` | unchanged, shared by both surfaces |
| `libs/telegram/llm_message.py` | unchanged (`send_llm_text` already splits >4096 by paragraph) |
| `potential/flows/text_input_cli.py` (moved from `libs/flows/`) | normalizer flow rewired to `run_once`; full FSM-history prompt + "ТЕКУЩИЙ ТЕКСТ (правим его)" anchor; normalizer banner; clear-boundaries |
| `potential/flows/normalizer_templates.py` (new) | `NormalizerBannerTemplates.could_not_process()` (RU/UZ, with «Отмена») |
| `potential/middleware/normalizer_kill.py` (moved from `libs/middleware/dialog/`) | unchanged logic; new import path |
| `potential/providers/normalizer.py` | regular `NormalizerProcessManager` → `model=MODEL_OPUS` |
| `potential/features/potential_pipeline/handlers/**` (22 import lines) | `libs.flows.text_input_cli`→`potential.flows.text_input_cli`; `libs.middleware.dialog.normalizer_kill`→`potential.middleware.normalizer_kill` |
| `qa/features/qa_assistant/handlers/handler.py` | `run_once`; single message; `finally` guarded state-reset; banner; Redis `(q,a)` history feed |
| `qa/features/qa_assistant/templates.py` | `QATemplates.could_not_answer()` (RU/UZ) |
| `qa/repositories/redis_qa_session.py` | `add_pair`/`get_pairs` + cap-trim + history TTL; clear history on tab-leave |
| `qa/services/qa_tab_service.py` | `enter()` no longer pre-spawns; calls `leave_claude_surface` (entry catch-all) |
| `call_bot/features/trainee/handlers/start.py` | `/start` cleanup: `cancel_pending(tid)` + `state.set_state(None)` (frees a stranded claude lock; no cross-project import) |

---

## Task 0: Branch + baseline (no code)

- [ ] **Step 1: Confirm on `master`, tree clean for THIS phase's paths**

Run: `git status --short`
Expected: clean (or only unrelated other-phase files — do NOT touch them; commit ONLY this phase's exact paths per the handoff gotcha #13).

- [ ] **Step 2: Green baseline**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/qa/ -q`
Expected: PASS (record the count, e.g. `NNNN passed`).

---

## Task A: Engine — process-per-question + per-read idle-timeout (in place)

Spawn a fresh process per `send()`, read stdout with a per-read 120 s idle deadline, reap in `finally`. Keep the delta yields for now (the draft consumer still reads them — removed in Task B) so the suite stays green.

**Files:**
- Modify: `libs/services/claude_process_manager.py`
- Test: `tests/libs/services/test_claude_process_manager.py`

- [ ] **Step 1: Write the failing test — idle window resets per line (no whole-answer cut)**

Add to `tests/libs/services/test_claude_process_manager.py`. Use a fake stdout whose `readline()` returns queued byte-lines with a small inter-line gap, plus a patched tiny idle window — proving each readline is independently timed.

```python
import asyncio
import json
from unittest.mock import patch

import pytest

from libs.services import claude_process_manager as cpm
from libs.services.claude_process_manager import ClaudeProcessManager


class _FakeStdout:
    """readline() yields each queued line after `gap` seconds, then EOF (b'')."""

    def __init__(self, lines: list[bytes], gap: float) -> None:
        self._lines = lines
        self._gap = gap
        self._i = 0

    async def readline(self) -> bytes:
        if self._i >= len(self._lines):
            return b""
        await asyncio.sleep(self._gap)
        line = self._lines[self._i]
        self._i += 1
        return line


class _FakeStdin:
    def write(self, _data: bytes) -> None: ...
    async def drain(self) -> None: ...


class _FakeProc:
    def __init__(self, stdout: _FakeStdout) -> None:
        self.stdin = _FakeStdin()
        self.stdout = stdout
        self.stderr = None
        self.pid = 4321
        self.returncode = None

    def terminate(self) -> None:
        self.returncode = -15

    def kill(self) -> None:
        self.returncode = -9

    async def wait(self) -> int:
        self.returncode = self.returncode or 0
        return self.returncode


def _result_line(text: str) -> bytes:
    return (json.dumps({"type": "result", "result": text}) + "\n").encode()


async def _collect(mgr: ClaudeProcessManager, tid: int, prompt: str) -> list:
    return [e async for e in mgr.send(tid, prompt)]


async def test_idle_window_is_per_read_not_whole_answer() -> None:
    # 3 lines, each 0.03s apart (total 0.09s > a hypothetical small whole-answer
    # cap) but each gap < the 0.05s per-read window → NO cut, end delivered.
    lines = [_result_line("done")]
    stdout = _FakeStdout([
        (json.dumps({"type": "system", "subtype": "compact_boundary"}) + "\n").encode(),
        (json.dumps({"type": "system", "subtype": "compact_boundary"}) + "\n").encode(),
        *lines,
    ], gap=0.03)
    proc = _FakeProc(stdout)

    mgr = ClaudeProcessManager(cwd="/tmp")
    with (
        patch.object(cpm, "_STREAM_IDLE_TIMEOUT", 0.05),
        patch("asyncio.create_subprocess_exec", return_value=_make_awaitable(proc)),
    ):
        events = await _collect(mgr, 111, "hi")

    kinds = [e.kind for e in events]
    assert "end" in kinds
    assert events[-1].kind == "end"
    assert events[-1].text == "done"


def _make_awaitable(value):
    async def _coro(*_a, **_k):
        return value
    return _coro()
```

- [ ] **Step 2: Run it — expect FAIL**

Run: `pytest tests/libs/services/test_claude_process_manager.py::test_idle_window_is_per_read_not_whole_answer -v`
Expected: FAIL — `_STREAM_IDLE_TIMEOUT` does not exist yet; `send()` still uses the whole-answer `asyncio.timeout`.

- [ ] **Step 3: Write the failing test — silence past the window kills + errors + logs idle_s**

```python
async def test_idle_timeout_fires_on_silence(caplog) -> None:
    class _HangStdout:
        async def readline(self) -> bytes:
            await asyncio.Event().wait()  # never returns
            return b""

    proc = _FakeProc(_HangStdout())  # type: ignore[arg-type]
    mgr = ClaudeProcessManager(cwd="/tmp")
    with (
        patch.object(cpm, "_STREAM_IDLE_TIMEOUT", 0.02),
        patch("asyncio.create_subprocess_exec", return_value=_make_awaitable(proc)),
    ):
        events = await _collect(mgr, 222, "hi")

    assert events[-1].kind == "error"
    assert events[-1].text == "timeout"
    # process was reaped (terminate/kill called via finally → stop)
    assert proc.returncode is not None
```

(Assert the `claude_process_stream_timeout` event + `idle_s` via the structlog capture fixture the repo already uses — mirror an existing test in this file for the exact `caplog`/`capture_logs` pattern.)

- [ ] **Step 4: Run it — expect FAIL**

Run: `pytest tests/libs/services/test_claude_process_manager.py::test_idle_timeout_fires_on_silence -v`
Expected: FAIL.

- [ ] **Step 5: Implement — per-read idle-timeout + process-per-question + reap-in-finally**

In `libs/services/claude_process_manager.py`:

Replace the constant:
```python
# Per-read idle deadline (design §2.6): each stdout line resets the window;
# fires ONLY on real silence. Replaces the old whole-answer 60 s cap that cut
# long-but-healthy Opus answers. 120 s covers Opus thinking before its first token.
_STREAM_IDLE_TIMEOUT: float = 120.0
```
Delete `_STREAM_TIMEOUT`.

Rewrite `send()` (process-per-question — always spawn fresh via `start()`, single stdin write, per-read `wait_for`, reap in `finally`):
```python
async def send(self, telegram_id: int, question: str) -> AsyncIterator[StreamEvent]:
    # Process-per-question (design §2.1): a FRESH `claude -p` for every question,
    # exactly ONE stdin message, read stdout to completion, then exit. No second
    # stdin write → the #3187 stdin-hang cannot occur; the process lifetime ==
    # the request → the busy lock is self-healing.
    await self.start(telegram_id)
    proc = self._processes[telegram_id]
    assert proc.stdin is not None
    assert proc.stdout is not None

    msg = json.dumps(
        {"type": "user", "message": {"role": "user", "content": question}}
    )
    proc.stdin.write((msg + "\n").encode())
    await proc.stdin.drain()
    logger.info("claude_process_message_sent", tid=telegram_id, question=question)

    answer = ""
    try:
        while True:
            try:
                raw_line = await asyncio.wait_for(
                    proc.stdout.readline(), _STREAM_IDLE_TIMEOUT
                )
            except TimeoutError:
                logger.warning(
                    "claude_process_stream_timeout",
                    tid=telegram_id,
                    idle_s=_STREAM_IDLE_TIMEOUT,
                )
                yield StreamEvent(kind="error", text="timeout")
                return
            if not raw_line:  # EOF — stdout closed
                break
            line = raw_line.decode().strip()
            if not line:
                continue
            logger.debug("claude_process_raw_line", tid=telegram_id, line=line[:300])
            raw = parse_stream_line(line)
            if raw is None:
                continue
            if raw.kind == "text_delta":
                answer += raw.text
                yield StreamEvent(kind="text", text=answer)
            elif raw.kind == "thinking_delta":
                yield StreamEvent(kind="thinking", text=raw.text)
            elif raw.kind == "text":
                answer = raw.text or answer
            elif raw.kind == "thinking":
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
                    "claude_process_stream_error", tid=telegram_id, error=raw.text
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
    finally:
        # Reap the short-lived process on every exit (end / error / timeout /
        # caller-cancel). stop_background is free if it already exited. With
        # aclosing() at the call site this finally runs on cancel too, so a
        # cancelled runner task (e.g. /start mid-answer) still reaps the OS proc.
        self.stop_background(telegram_id)
        logger.info("claude_process_finished", tid=telegram_id)
```

Remove the now-unused `claude_process_auto_start` log line and the old `asyncio.timeout` block. Keep `start`/`stop`/`stop_background`/`stop_all`/`is_alive`/`parse_stream_line` as-is. Remove the `asyncio` `timeout` reliance (still `import asyncio` for `wait_for`).

- [ ] **Step 6: Run the engine tests — expect PASS**

Run: `pytest tests/libs/services/test_claude_process_manager.py -v`
Expected: PASS (update any existing test that asserted the old `_STREAM_TIMEOUT`/whole-answer-timeout or warm-reuse `is_alive` between sends — each `send()` now spawns fresh and reaps; a test asserting "second send reuses the process" must flip to "second send spawns a new process").

- [ ] **Step 7: Full suite green (draft consumer still works via the cold path)**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/qa/ -q`
Expected: PASS. The normalizer's warm-vs-cold branch now always takes the cold path (process reaped between sends), which is fine. Fix any test that asserted warm-process reuse.

- [ ] **Step 8: Commit**

```bash
git add libs/services/claude_process_manager.py tests/libs/services/test_claude_process_manager.py
git commit -m "refactor(claude): process-per-question + per-read 120s idle-timeout

Fresh claude -p per question (no 2nd stdin write → kills #3187 hang); reap in
finally; whole-answer 60s cap → per-read idle wait_for(readline(), 120).

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

## Task B: Rename `claude_streaming`→`claude_runner` + `run_once` (drop the draft surface)

Replace `stream_to_draft` (Telegram draft) with `run_once` (a normal placeholder message + an editMessageText animation). Convert `_pending: set`→`dict[tid, Task]`, add `cancel_pending`. Rewire both consumers (QA handler + normalizer flow) to `run_once`. Simplify `send()` to stop yielding deltas (nothing consumes them now).

**Files:**
- Rename: `libs/services/claude_streaming.py` → `libs/services/claude_runner.py`
- Modify: `libs/services/claude_process_manager.py` (drop delta yields)
- Modify: `qa/features/qa_assistant/handlers/handler.py`, `libs/flows/text_input_cli.py` (still in libs here; moved in Task D)
- Modify: `tests/mock_server/client.py` (drain import path)
- Delete: `tests/libs/services/test_claude_streaming.py` draft tests; `tests/libs/flows/test_text_input_cli_draft_flow.py`
- Create: `tests/libs/services/test_claude_runner.py`

- [ ] **Step 1: Write the failing test for `run_once`**

Create `tests/libs/services/test_claude_runner.py`:
```python
import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

from libs.services.claude_runner import run_once


class _FakeMgr:
    def __init__(self, events: list) -> None:
        self._events = events

    async def send(self, _tid: int, _prompt: str):
        for e in self._events:
            yield e


def _evt(kind: str, text: str = ""):
    m = MagicMock()
    m.kind = kind
    m.text = text
    return m


async def test_run_once_returns_text_no_draft_call() -> None:
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=777)
    mgr = _FakeMgr([_evt("end", "Привет, это ответ")])

    text, error = await run_once(bot, chat_id=123, process_manager=mgr, prompt="hi")

    assert text == "Привет, это ответ"
    assert error is None
    # No draft API on the new surface.
    assert not hasattr(bot.send_message_draft, "assert_called") or not bot.send_message_draft.called
    # placeholder was sent then deleted (animation surface).
    bot.send_message.assert_awaited()
    bot.delete_message.assert_awaited_with(123, 777)


async def test_run_once_surfaces_error() -> None:
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=1)
    mgr = _FakeMgr([_evt("error", "overloaded 529")])

    text, error = await run_once(bot, chat_id=1, process_manager=mgr, prompt="hi")
    assert error == "overloaded 529"
```

- [ ] **Step 2: Run — expect FAIL (module not found / run_once missing)**

Run: `pytest tests/libs/services/test_claude_runner.py -v`
Expected: FAIL — `libs.services.claude_runner` does not exist yet.

- [ ] **Step 3: Create `libs/services/claude_runner.py`**

`git mv libs/services/claude_streaming.py libs/services/claude_runner.py`, then replace its body:
```python
"""Shared Claude runner — placeholder + waiting animation + run-once, fire-and-forget."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Awaitable, Callable, Coroutine
from typing import Any

import structlog
from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
    TelegramRetryAfter,
)

from libs.services.claude_process_manager import ClaudeProcessManager
from libs.templates.claude_banners import ClaudeBannerTemplates
from libs.templates.waiting_phrases import get_random_phrase

logger = structlog.get_logger(__name__)

# editMessageText is flood-safe at ~1 edit/s/message; 1.5 s leaves margin (design §2.4).
_ANIM_INTERVAL: float = 1.5
_TG_EDIT_ERRORS = (TelegramBadRequest, TelegramNotFound, TelegramRetryAfter)

# Per-tid in-flight runner tasks (design §2.10/§4.1): a dict (not a set) so cleanup
# can cancel exactly one trainee's task. drain_pending_streams() is still called by
# the mock client _drain_all_renders (tests/mock_server, testing.md §21).
_pending: dict[int, asyncio.Task[None]] = {}


def _on_done(task: asyncio.Task[None]) -> None:
    for tid, t in list(_pending.items()):
        if t is task:
            del _pending[tid]
            break
    if not task.cancelled() and (exc := task.exception()) is not None:
        logger.error("claude_stream_error", task_name=task.get_name(), exc_info=exc)


def fire_and_forget_stream(coro: Coroutine[Any, Any, None], *, tid: int, name: str) -> None:
    task = asyncio.create_task(coro, name=name)
    _pending[tid] = task
    task.add_done_callback(_on_done)


def cancel_pending(tid: int) -> None:
    """Cancel a trainee's in-flight runner task (its send() finally reaps the proc)."""
    task = _pending.get(tid)
    if task is not None and not task.done():
        task.cancel()


async def drain_pending_streams() -> None:
    if _pending:
        await asyncio.gather(*_pending.values(), return_exceptions=True)


async def _animate(bot: Bot, chat_id: int, message_id: int) -> None:
    """Edit the placeholder with a fresh random phrase every ~1.5 s until cancelled."""
    while True:
        await asyncio.sleep(_ANIM_INTERVAL)
        with contextlib.suppress(*_TG_EDIT_ERRORS):
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text=get_random_phrase(),
                parse_mode=None,
            )


async def run_once(
    bot: Bot,
    chat_id: int,
    process_manager: ClaudeProcessManager,
    prompt: str,
) -> tuple[str, str | None]:
    """Run one fresh Claude process behind a placeholder + waiting animation.

    Returns (final_text, error). The caller renders the final answer/banner and
    tracks message ids; this helper owns ONLY the transient placeholder.
    """
    try:
        placeholder = await bot.send_message(chat_id, get_random_phrase(), parse_mode=None)
    except TelegramForbiddenError as e:
        # Bot blocked before we could even show a placeholder — never silently die.
        logger.error("claude_placeholder_send_failed", tid=chat_id, error=str(e))
        return "", f"placeholder send failed: {e}"

    anim = asyncio.create_task(
        _animate(bot, chat_id, placeholder.message_id), name=f"claude-anim-{chat_id}"
    )
    answer = ""
    error_text: str | None = None
    try:
        # aclosing → send()'s finally (process reap) runs even if WE are cancelled.
        async with contextlib.aclosing(process_manager.send(chat_id, prompt)) as stream:
            async for event in stream:
                if event.kind == "end":
                    answer = event.text or answer
                    break
                if event.kind == "error":
                    error_text = event.text
                    break
                if event.kind == "retry":
                    with contextlib.suppress(*_TG_EDIT_ERRORS):
                        await bot.edit_message_text(
                            chat_id=chat_id,
                            message_id=placeholder.message_id,
                            text=ClaudeBannerTemplates.retry_message(event.text),
                            parse_mode=None,
                        )
                elif event.kind == "compacting":
                    with contextlib.suppress(*_TG_EDIT_ERRORS):
                        await bot.edit_message_text(
                            chat_id=chat_id,
                            message_id=placeholder.message_id,
                            text=ClaudeBannerTemplates.compacting_message(),
                            parse_mode=None,
                        )
    except OSError as e:
        # subprocess spawn / pipe failure → standard error banner upstream.
        error_text = f"process spawn/stream failed: {e}"
    finally:
        # Ordering (design §16): cancel the animation FIRST, await it, THEN delete
        # the placeholder — a late animation edit racing the delete only hits a
        # suppressed TelegramBadRequest.
        anim.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await anim
        with contextlib.suppress(TelegramBadRequest, TelegramNotFound):
            await bot.delete_message(chat_id, placeholder.message_id)

    return answer, error_text


async def leave_claude_surface(
    tid: int,
    managers: tuple[ClaudeProcessManager, ...],
    *,
    after: Callable[[], Awaitable[None]] | None = None,
) -> None:
    """Unified catch-all cleanup (design §4.1): cancel the in-flight runner task,
    stop every given manager's process for this tid (free if none), then run the
    surface-specific memory-clear + state-reset (`after`). Safe to over-call:
    stop_background on an absent process is a no-op."""
    cancel_pending(tid)
    for manager in managers:
        manager.stop_background(tid)
    if after is not None:
        await after()
    logger.info("claude_surface_left", tid=tid)
```

- [ ] **Step 4: Drop delta yields in `send()` (nothing consumes them now)**

In `libs/services/claude_process_manager.py::send()`, simplify the per-line handling: keep accumulating `answer` but stop yielding `text`/`thinking`:
```python
            if raw.kind == "text_delta":
                answer += raw.text
            elif raw.kind == "text":
                answer = raw.text or answer
            elif raw.kind in ("thinking", "thinking_delta"):
                continue
            elif raw.kind == "retry":
                yield StreamEvent(kind="retry", text=raw.text)
            elif raw.kind == "compacting":
                yield StreamEvent(kind="compacting", text="")
            elif raw.kind == "end":
                ...  # unchanged
            elif raw.kind == "error":
                ...  # unchanged
```
(`run_once` only acts on `retry`/`compacting`/`end`/`error`; the `answer` accumulation is the empty-`result` fallback.)

- [ ] **Step 5: Rewire QA handler to `run_once`**

In `qa/features/qa_assistant/handlers/handler.py`, change the import + the call (keep the rest until Task E):
```python
from libs.services.claude_runner import fire_and_forget_stream, run_once
```
```python
    final_text, error_text = await run_once(bot, telegram_id, process_manager, question)
```
And `fire_and_forget_stream(on_question_logic(...), tid=tid, name=f"qa-stream-{tid}")` (add `tid=`).

- [ ] **Step 6: Rewire normalizer flow to `run_once`** (file still in `libs/` here)

In `libs/flows/text_input_cli.py`:
- import: `from libs.services.claude_runner import fire_and_forget_stream, run_once` (drop `stream_to_draft`, `waiting_animation`).
- in `_normalization_task`: `final_text, error_text = await run_once(bot, tid, process_manager, prompt)`.
- the `fire_and_forget_stream(_normalization_task(...), tid=tid, name=...)` (add `tid=`).
- in `handle_confirm_callback`, replace the translate-turn manual draft animation (lines ~337-363) with `run_once`:
```python
    translated, translate_error_text = await run_once(
        bot, tid, process_manager, _translate_prompt(lang, last_text)
    )
```
Delete the `draft_id`, `waiting_animation` task, and the `send_message_draft("​")` finally block; delete the now-unused `random` import if nothing else uses it.

- [ ] **Step 7: Update mock client drain import**

In `tests/mock_server/client.py` (~line 121):
```python
    from libs.services.claude_runner import drain_pending_streams
```

- [ ] **Step 8: Delete the draft tests; update streaming-template test imports**

```bash
git rm tests/libs/flows/test_text_input_cli_draft_flow.py
git rm tests/libs/services/test_claude_streaming.py
```
(Their coverage moves to `test_claude_runner.py` + Task D/E flow tests.)

- [ ] **Step 9: Run new + affected tests — expect PASS**

Run: `pytest tests/libs/services/test_claude_runner.py tests/libs/flows/ tests/qa/ -q`
Expected: PASS (fix any `test_text_input_cli.py` / `test_normalizer_lifecycle_driftlock.py` references to `stream_to_draft`/`claude_streaming` → `run_once`/`claude_runner`).

- [ ] **Step 10: Full suite green**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/qa/ -q`
Expected: PASS.

- [ ] **Step 11: Commit**

```bash
git add -A libs/services/claude_runner.py libs/services/claude_process_manager.py \
  qa/features/qa_assistant/handlers/handler.py libs/flows/text_input_cli.py \
  tests/mock_server/client.py tests/libs/services/test_claude_runner.py tests/libs/flows/ \
  tests/libs/services/ tests/qa/
git rm --cached --ignore-unmatch tests/libs/services/test_claude_streaming.py tests/libs/flows/test_text_input_cli_draft_flow.py
git commit -m "refactor(claude): claude_streaming→claude_runner, run_once placeholder (no draft)

One placeholder message + editMessageText animation replaces the Telegram draft;
_pending set→dict[tid,Task] + cancel_pending; both surfaces use run_once.

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

## Task C: Rename templates `claude_streaming`→`claude_banners` + drop `thinking_prefix`

**Files:**
- Rename: `libs/templates/claude_streaming.py` → `libs/templates/claude_banners.py`
- Rename class: `ClaudeStreamingTemplates` → `ClaudeBannerTemplates`
- Modify importers: `libs/services/claude_runner.py` (already imports `claude_banners` per Task B), `qa/.../handler.py`, `libs/flows/text_input_cli.py`
- Modify tests: `tests/libs/templates/test_claude_streaming.py`→`test_claude_banners.py`, `tests/qa/features/qa_assistant/test_templates.py`, `tests/libs/flows/test_normalizer_lifecycle_driftlock.py`

- [ ] **Step 1: Move + rename class + drop `thinking_prefix`**

```bash
git mv libs/templates/claude_streaming.py libs/templates/claude_banners.py
git mv tests/libs/templates/test_claude_streaming.py tests/libs/templates/test_claude_banners.py
```
In `claude_banners.py`: rename `class ClaudeStreamingTemplates` → `class ClaudeBannerTemplates`; DELETE the `thinking_prefix()` staticmethod (only fed the deleted thinking-draft). Keep `classify_error`, `ClassifiedError`, `_SEVERITY`, the five infra banners, `retry_message`, `compacting_message`.

- [ ] **Step 2: Rewrite importers (scripted)**

```bash
grep -rln "ClaudeStreamingTemplates\|templates.claude_streaming\|templates import claude_streaming" --include=*.py . \
  | xargs sed -i 's/templates\.claude_streaming/templates.claude_banners/g; s/ClaudeStreamingTemplates/ClaudeBannerTemplates/g'
```
Verify nothing else references the old names:
```bash
grep -rn "ClaudeStreamingTemplates\|claude_streaming" --include=*.py . ; echo "exit=$?"
```
Expected: only matches (if any) are in `docs/`/specs (handled in Task I); zero in `.py`.

- [ ] **Step 3: Run — expect PASS**

Run: `pytest tests/libs/templates/test_claude_banners.py tests/qa/ tests/libs/flows/ -q`
Expected: PASS (remove any `thinking_prefix` assertion in tests).

- [ ] **Step 4: Full suite + commit**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/qa/ -q` → PASS
```bash
git add -A libs/templates/ tests/libs/templates/ qa/ libs/flows/text_input_cli.py tests/
git commit -m "refactor(claude): templates claude_streaming→claude_banners, drop thinking_prefix

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

## Task D: Move normalizer flow + kill-middleware into `potential/` + Redis full-history + anchor + Opus-safe banner

The flow + its kill-middleware are normalizer-only; they leave `libs/` (which must not import `potential`). Also expand the memory from `last_normalized_text` to the FULL correction chronology, add the "current text" anchor, and add the surface-specific banner.

**Files:**
- Move: `libs/flows/text_input_cli.py` → `potential/flows/text_input_cli.py`
- Move: `libs/middleware/dialog/normalizer_kill.py` → `potential/middleware/normalizer_kill.py`
- Create: `potential/flows/__init__.py`, `potential/middleware/__init__.py` (if absent)
- Create: `potential/flows/normalizer_templates.py`
- Modify: 22 import lines across `potential/features/potential_pipeline/handlers/**` + `__init__.py`
- Modify/move tests under `tests/potential/` (from `tests/libs/flows/`, `tests/libs/middleware/test_normalizer_kill.py`)

- [ ] **Step 1: Create the normalizer banner template + its UZ test**

Create `potential/flows/normalizer_templates.py`:
```python
from __future__ import annotations

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class NormalizerBannerTemplates:
    @staticmethod
    def could_not_process() -> str:
        # Surface-specific catch-all (design §2.8): the normalizer screen always
        # carries a «Отмена» button, so the banner points at it.
        return _t(
            ru="⚠️ Не получилось обработать. Попробуйте ещё раз или нажмите «Отмена».",
            uz=(
                "⚠️ Qayta ishlab bo'lmadi. Qaytadan urinib ko'ring "
                "yoki «Bekor qilish» tugmasini bosing."
            ),
        )
```
Test `tests/potential/flows/test_normalizer_templates.py` asserting both branches via `_lang_var.set("uz")` (mirror an existing templates test).

- [ ] **Step 2: Move the files (git mv) + create packages**

```bash
mkdir -p potential/flows potential/middleware
[ -f potential/flows/__init__.py ] || : > potential/flows/__init__.py
[ -f potential/middleware/__init__.py ] || : > potential/middleware/__init__.py
git mv libs/flows/text_input_cli.py potential/flows/text_input_cli.py
git mv libs/middleware/dialog/normalizer_kill.py potential/middleware/normalizer_kill.py
```

- [ ] **Step 3: Rewrite import paths across consumers (scripted)**

```bash
grep -rln "libs.flows.text_input_cli" --include=*.py potential tests \
  | xargs sed -i 's/libs\.flows\.text_input_cli/potential.flows.text_input_cli/g'
grep -rln "libs.middleware.dialog.normalizer_kill" --include=*.py potential tests \
  | xargs sed -i 's/libs\.middleware\.dialog\.normalizer_kill/potential.middleware.normalizer_kill/g'
```
Verify zero stragglers:
```bash
grep -rn "libs.flows.text_input_cli\|libs.middleware.dialog.normalizer_kill" --include=*.py . ; echo "exit=$?"
```
Expected: zero matches in `.py` (docstring mentions in `libs/flows/__init__.py`/`text_input_llm.py` → update those two comment lines to drop the stale `text_input_cli` reference).

- [ ] **Step 4: Write the failing test — full-history prompt + current-text anchor**

Create `tests/potential/flows/test_normalizer_history_prompt.py`. Drive `start_cli_normalization` for a 2nd correction; assert `run_once` is called with a prompt that (a) contains BOTH the first input and the prior normalized output, and (b) ends with the `ТЕКУЩИЙ ТЕКСТ (правим его):` anchor carrying the latest text.
```python
from unittest.mock import AsyncMock, patch

import pytest

from potential.flows import text_input_cli


async def test_second_correction_feeds_full_history_with_anchor(make_fsm) -> None:
    state = make_fsm({
        "contact_id": 42,
        "normalizer_history": [{"in": "пришла сдавать", "out": "Сдала анализы"}],
        "last_normalized_text": "Сдала анализы",
        "correction_count": 1,
    })
    msg = AsyncMock(); msg.from_user.id = 7; msg.text = "добавь дату 5 мая"; msg.message_id = 1
    bot = AsyncMock()
    mgr = AsyncMock()
    captured: dict[str, str] = {}

    async def _fake_run_once(_bot, _tid, _mgr, prompt):
        captured["prompt"] = prompt
        return "Сдала анализы 5 мая", None

    with patch.object(text_input_cli, "run_once", _fake_run_once):
        await text_input_cli.start_cli_normalization(
            msg, state, bot, mgr, event_context="анализы"
        )
        # drain the fire-and-forget task
        await text_input_cli.drain_pending_streams()

    p = captured["prompt"]
    assert "пришла сдавать" in p           # original input in history
    assert "Сдала анализы" in p            # prior output in history
    assert "ТЕКУЩИЙ ТЕКСТ (правим его):" in p
    assert p.rstrip().endswith("Сдала анализы")  # anchor carries the latest text
```
(Provide a `make_fsm` helper/fixture returning a minimal `FSMContext` over fakeredis, or reuse the existing FSM test helper in `tests/potential/`.)

- [ ] **Step 5: Run — expect FAIL**

Run: `pytest tests/potential/flows/test_normalizer_history_prompt.py -v`
Expected: FAIL — the flow still builds the old single-`last_normalized` prompt.

- [ ] **Step 6: Implement full-history + anchor in `potential/flows/text_input_cli.py`**

Replace the prompt-build in `start_cli_normalization` (remove the warm-vs-cold `is_alive` branch — always cold now). Maintain a `normalizer_history: list[dict]` in FSM data (`{"in": raw_text, "out": normalized}`), appended in `_normalization_task` on success. Build the prompt:
```python
def _build_normalizer_prompt(
    *, event_context: str, existing_text: str | None, raw_text: str,
    history: list[dict[str, str]], last_normalized: str,
) -> str:
    if not history:
        if existing_text:
            body = (
                f"ДЕЙСТВИЕ: дополнение лечения\n"
                f"ТЕКУЩЕЕ ЛЕЧЕНИЕ: {existing_text}\n"
                f"НОВЫЙ ВВОД: {raw_text}"
            )
        else:
            body = f"КОНТЕКСТ: {event_context}\nВВОД: {raw_text}"
        return body
    chrono = "\n".join(
        f"Менеджер: {h['in']}\nИтог: {h['out']}" for h in history
    )
    # The anchor is the model's contract (design §2.2/§8): edit THIS text, never
    # resurrect an older draft into a clinical record.
    return (
        f"КОНТЕКСТ: {event_context}\n"
        f"ИСТОРИЯ ПРАВОК:\n{chrono}\n"
        f"Менеджер просит: {raw_text}\n"
        f"ТЕКУЩИЙ ТЕКСТ (правим его): {last_normalized}"
    )
```
Wrap with the existing `OUTPUT-LANGUAGE: {current_lang()}` prefix (one wrap, all branches — unchanged). Apply the soft cap (`~8 steps / ~3500 chars`) by trimming whole oldest history entries before building. Delete the dead `await process_manager.stop(tid, reason="fresh_start")` warm-kill (process-per-question already starts clean) — instead, the ENTRY now calls `leave_claude_surface` (wired in Task G) which clears history at the start of a NEW normalization.

In `_normalization_task` success path: append `{"in": raw_text, "out": normalized}` to `normalizer_history` (carry `raw_text` through; add it to the task args or read `original_text` from FSM data) + keep `last_normalized_text=normalized`. Trim to the cap.

Replace the error-banner text with the surface banner when the category is the generic catch-all:
```python
classified = ClaudeBannerTemplates.classify_error(error_text or "")
banner = (
    NormalizerBannerTemplates.could_not_process()
    if classified.category == "unknown"
    else classified.text
)
```
(Keep the severity-routed log via `classified.severity` exactly as today; serious → error topic.) Drop the now-unreachable `stop_background(reason="error"/"confirm")` calls — the process is already reaped by `send()`'s `finally`. Keep the translate-turn empty-guard + its serious-severity log (Task B already swapped it to `run_once`).

- [ ] **Step 7: Run — expect PASS**

Run: `pytest tests/potential/flows/ -q`
Expected: PASS.

- [ ] **Step 8: Move + fix the relocated flow/middleware tests**

```bash
git mv tests/libs/flows/test_text_input_cli.py tests/potential/flows/test_text_input_cli.py
git mv tests/libs/flows/test_delete_cli_messages.py tests/potential/flows/test_delete_cli_messages.py
git mv tests/libs/flows/test_normalizer_lifecycle_driftlock.py tests/potential/flows/test_normalizer_lifecycle_driftlock.py
git mv tests/libs/middleware/test_normalizer_kill.py tests/potential/middleware/test_normalizer_kill.py
mkdir -p tests/potential/flows tests/potential/middleware
```
Fix their imports (paths + `claude_runner`/`claude_banners`) and any assertion on the deleted warm-branch / `stop(reason="fresh_start")` / draft. The `test_normalizer_lifecycle_driftlock.py` source-grep targets move with the file — repoint the greps at `potential/flows/text_input_cli.py` + `potential/middleware/normalizer_kill.py`.

- [ ] **Step 9: Full suite green + commit**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/qa/ -q` → PASS
```bash
git add -A potential/ libs/flows/__init__.py libs/flows/text_input_llm.py tests/potential/ tests/libs/
git commit -m "refactor(normalizer): move text_input_cli+normalizer_kill libs→potential; Redis full-history + current-text anchor + Opus-safe banner

libs no longer imports potential; normalizer prompt carries the full correction
chronology with a ТЕКУЩИЙ ТЕКСТ anchor; surface banner with «Отмена».

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

## Task E: QA handler — finally lock, history pairs, self-heal, banner

**Files:**
- Modify: `qa/features/qa_assistant/handlers/handler.py`
- Modify: `qa/repositories/redis_qa_session.py`
- Modify: `qa/features/qa_assistant/templates.py`
- Modify: `qa/services/qa_tab_service.py`
- Test: `tests/qa/features/qa_assistant/handlers/`, `tests/qa/...redis_qa_session`, `tests/qa/.../test_templates.py`

- [ ] **Step 1: Write the failing test — Redis `(q,a)` pairs + cap-trim**

```python
from fakeredis.aioredis import FakeRedis
import pytest
from qa.repositories.redis_qa_session import RedisQASession


async def test_pairs_roundtrip_and_cap_trim() -> None:
    s = RedisQASession(FakeRedis(decode_responses=True))
    for i in range(25):
        await s.add_pair(7, f"q{i}", f"a{i}")
    pairs = await s.get_pairs(7)
    assert len(pairs) <= 20                      # soft cap on pair count
    assert pairs[-1] == ("q24", "a24")           # newest kept
    assert all(isinstance(p, tuple) for p in pairs)
    await s.clear(7)
    assert await s.get_pairs(7) == []
```

- [ ] **Step 2: Run — expect FAIL** (`add_pair`/`get_pairs` missing)

Run: `pytest tests/qa/features/qa_assistant/test_redis_qa_session.py -v` → FAIL

- [ ] **Step 3: Implement history pairs in `redis_qa_session.py`**

```python
_HISTORY_TTL: int = 604800          # 7 days, matches the FSM RedisStorage safety net
_MAX_PAIRS: int = 20
_MAX_CHARS: int = 6000


class RedisQASession:
    __slots__ = ("_redis",)
    ...

    async def add_pair(self, telegram_id: int, question: str, answer: str) -> None:
        key = f"{_KEY_PREFIX}:{telegram_id}:history"
        raw = await self._redis.get(key)
        pairs: list[list[str]] = json.loads(raw) if raw else []
        pairs.append([question, answer])
        pairs = _trim_pairs(pairs)               # drop whole oldest pairs over cap
        await self._redis.set(key, json.dumps(pairs), ex=_HISTORY_TTL)

    async def get_pairs(self, telegram_id: int) -> list[tuple[str, str]]:
        key = f"{_KEY_PREFIX}:{telegram_id}:history"
        raw = await self._redis.get(key)
        if not raw:
            return []
        return [(q, a) for q, a in json.loads(raw)]

    async def clear(self, telegram_id: int) -> None:
        await self._redis.unlink(
            f"{_KEY_PREFIX}:{telegram_id}:msg_ids",
            f"{_KEY_PREFIX}:{telegram_id}:history",
        )
```
`_trim_pairs` (module function): drop oldest WHOLE pairs while `len(pairs) > _MAX_PAIRS` or total chars `> _MAX_CHARS` (design §12.15 — never half a pair).

- [ ] **Step 4: Run — expect PASS** → `pytest tests/qa/features/qa_assistant/test_redis_qa_session.py -v`

- [ ] **Step 5: Write the failing handler test — lock freed in `finally` on EVERY path + history fed**

Handler integration test (MockTelegramBot or direct `on_question_logic` call):
- success → state ends `waiting_question`, `add_pair` called with (question, answer), single `send_llm_text` sent.
- `run_once` returns `error_text` → banner sent, state STILL ends `waiting_question` (finally), `qa_claude_error` logged at error.
- `run_once` raises → state STILL ends `waiting_question`.
```python
async def test_finally_frees_lock_on_error(...) -> None:
    ... patch run_once → return ("", "overloaded 529") ...
    await on_question_logic(...)
    assert (await state.get_state()) == QASg.waiting_question.state
```

- [ ] **Step 6: Run — expect FAIL** (current handler resets only on the happy path; the silent early-return strands it)

- [ ] **Step 7: Implement the new QA handler**

Add `QATemplates.could_not_answer()`:
```python
    @staticmethod
    def could_not_answer() -> str:
        return _t(
            ru="⚠️ Не получилось ответить. Задайте вопрос ещё раз.",
            uz="⚠️ Javob berib bo'lmadi. Savolni qaytadan yuboring.",
        )
```
Rewrite `on_question_logic` — feed history, single message, `finally` guarded reset, delete the silent early-return:
```python
async def on_question_logic(*, telegram_id, question, bot, process_manager, qa_session, state) -> None:
    try:
        pairs = await qa_session.get_pairs(telegram_id)
        prompt = build_qa_prompt(pairs, question)        # history + new question
        final_text, error_text = await run_once(bot, telegram_id, process_manager, prompt)

        if error_text is not None:
            classified = ClaudeBannerTemplates.classify_error(error_text)
            log = logger.error if classified.severity == "serious" else logger.warning
            log("qa_claude_error", tid=telegram_id, question=question,
                error=error_text, category=classified.category, severity=classified.severity)
            banner = (QATemplates.could_not_answer()
                      if classified.category == "unknown" else classified.text)
            await send_llm_text(bot, telegram_id, banner)
            return
        if not final_text:
            logger.error("qa_empty_answer", tid=telegram_id, question=question)
            await send_llm_text(bot, telegram_id, QATemplates.could_not_answer())
            return

        msgs = await send_llm_text(bot, telegram_id, final_text)
        for m in msgs:
            await qa_session.add_msg_id(telegram_id, m.message_id)
        await qa_session.add_pair(telegram_id, question, final_text)
        logger.info("qa_answer_sent", tid=telegram_id, question=question, answer=final_text)
    finally:
        # Guarded reset (design §2.5): always free the lock, but never clobber a
        # concurrent /start that already moved the shared FSM to None.
        if (await state.get_state()) == QASg.waiting_response.state:
            await state.set_state(QASg.waiting_question)
```
`build_qa_prompt(pairs, question)` (module helper): no pairs → `question`; else a compact `ПРЕДЫДУЩИЙ ДИАЛОГ:` block of `Менеджер: …/Ассистент: …` lines + `НОВЫЙ ВОПРОС: {question}`. Add `tid=tid` to `fire_and_forget_stream`.

- [ ] **Step 8: `QATabService.enter` no longer pre-spawns; entry catch-all**

In `qa/services/qa_tab_service.py`:
```python
    async def enter(self, telegram_id: int) -> str:
        # Process-per-question: no long-lived process to pre-spawn. Entry is the
        # catch-all cleanup (design §4.1) — clears stale history + any orphan proc.
        await leave_claude_surface(
            telegram_id, (self._process_manager,),
            after=lambda: self._qa_session.clear(telegram_id),
        )
        return QATemplates.enter_prompt()

    async def cleanup(self, telegram_id: int) -> list[int]:
        msg_ids = await self._qa_session.get_msg_ids(telegram_id)
        await leave_claude_surface(
            telegram_id, (self._process_manager,),
            after=lambda: self._qa_session.clear(telegram_id),
        )
        return msg_ids
```
(`leave_claude_surface` from `libs.services.claude_runner`. The FSM reset for QA on tab-leave is handled by the tab coordinator's existing flow / Task G `/start`; `enter` returning the prompt leaves the user in QA `waiting_question` via the tab handler that already sets it.) Confirm where `QASg.waiting_question` is set on QA entry (the tab handler) — keep that.

- [ ] **Step 9: Run QA tests + full suite + commit**

Run: `pytest tests/qa/ -q` → PASS; then full suite → PASS.
```bash
git add -A qa/ tests/qa/
git commit -m "feat(qa): finally-guarded lock, Redis (q,a) history, self-heal entry, banner

Delete the silent early-return that stranded the busy lock; reset state in finally
on every path; feed within-visit history; could_not_answer banner.

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

## Task F: All normalization → Opus 4.8

**Files:**
- Modify: `potential/providers/normalizer.py`
- Test: `tests/potential/providers/test_normalizer_provider.py` (or add to the existing provider test)

- [ ] **Step 1: Write the failing test**

```python
from potential.providers.normalizer import NormalizerProvider
from libs.services.claude_process_manager import MODEL_OPUS


async def test_regular_normalizer_uses_opus(settings) -> None:
    mgr = await _resolve(NormalizerProvider, settings)   # or construct directly
    assert mgr._model == MODEL_OPUS
```

- [ ] **Step 2: Run — expect FAIL** (regular normalizer is Sonnet today)

- [ ] **Step 3: Implement — one line**

In `potential/providers/normalizer.py::normalizer_process_manager`:
```python
        mgr = NormalizerProcessManager(
            cwd=settings.potential_normalizer_project_path,
            model=MODEL_OPUS,
        )
```
(`MODEL_OPUS` already imported; the alias resolves to current Opus = 4.8; NO `CLAUDE_CODE_EFFORT_LEVEL` set — default high is the quality we want.)

- [ ] **Step 4: Run — expect PASS** + full suite + commit

```bash
git add potential/providers/normalizer.py tests/potential/providers/
git commit -m "feat(normalizer): regular normalizer → Opus 4.8 (all normalization on Opus)

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

## Task G: `/start` global cleanup + entry/exit wiring (self-healing lock, all surfaces)

The QA enter/leave already wire `leave_claude_surface` (Task E) and the normalizer entry/cancel are covered by `NormalizerKillMiddleware` + the normalizer flow's `leave_claude_surface`-on-entry. This task adds the global `/start` cleanup and the normalizer ENTRY catch-all.

**Files:**
- Modify: `call_bot/features/trainee/handlers/start.py`
- Modify: `potential/flows/text_input_cli.py` (entry catch-all on the FIRST input)
- Test: `tests/call_bot/features/trainee/handlers/test_start*.py`, `tests/potential/flows/`

- [ ] **Step 1: Write the failing test — `/start` cancels an in-flight runner + resets FSM**

```python
async def test_start_frees_claude_lock(...) -> None:
    # FSM stuck in a busy state + a fake pending runner task registered for tid.
    ... set state to QASg.waiting_response; register a never-ending task via fire_and_forget_stream(..., tid=tid) ...
    await handle_cmd_start(..., state=state, ...)
    assert (await state.get_state()) is None
    # the pending runner task was cancelled
    assert claude_runner._pending.get(tid) is None or claude_runner._pending[tid].cancelled()
```

- [ ] **Step 2: Run — expect FAIL** (start.py neither resets FSM nor cancels claude tasks)

- [ ] **Step 3: Implement `/start` cleanup**

In `call_bot/features/trainee/handlers/start.py`:
- import `from libs.services.claude_runner import cancel_pending` (call_bot→libs only — boundary-safe; NO qa/potential import).
- add `state: FSMContext` to `cmd_start` (aiogram supplies it) and thread it into `handle_cmd_start`.
- at the top of `handle_cmd_start`, before the existing drain:
```python
    # /start is a hard reset of the tab UI. Free any stranded Claude lock:
    # cancel the in-flight runner (its send() finally reaps the OS process) and
    # reset the shared per-user FSM (clears any waiting_response/waiting_normalizing
    # busy flag + the normalizer's FSM-stored history). Process-per-question means
    # there is no long-lived process to stop — cancelling the one runner task is
    # the whole job (design §4.1, refined: no cross-project manager refs needed).
    cancel_pending(telegram_id)
    await state.set_state(None)
```
(QA Redis history is NOT cleared here — it is cleared at the next QA tab entry, the catch-all; avoids a cross-project import. Document this in the system spec.)

- [ ] **Step 4: Normalizer ENTRY catch-all (first input)**

In `potential/flows/text_input_cli.py::start_cli_normalization`, when `not history` (first input of a fresh normalization), call the entry cleanup BEFORE building the prompt so a previous abandoned normalization can't bleed context:
```python
    if not history:
        await leave_claude_surface(
            tid, (process_manager,),
            after=lambda: state.update_data(
                normalizer_history=[], last_normalized_text="", correction_count=0
            ),
        )
```
(Process-per-question already starts clean, but this guarantees the FSM history is reset at a new normalization regardless of how the previous one ended — the §4.1 catch-all. `NormalizerKillMiddleware` stays as the redundant Cancel-button safety net.)

- [ ] **Step 5: Run — expect PASS** + full suite

Run: `pytest tests/call_bot/features/trainee/ tests/potential/flows/ -q` → PASS; full suite → PASS.

- [ ] **Step 6: Commit**

```bash
git add -A call_bot/features/trainee/handlers/start.py potential/flows/text_input_cli.py tests/
git commit -m "feat(claude): /start frees stranded lock + normalizer entry catch-all cleanup

/start cancels the in-flight runner (reaps proc via finally) + resets the shared
FSM; a fresh normalization entry clears prior history. No cross-project imports.

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

## Task H: Mock-parity verify + drift-locks + `/mock-sync`

**Files:**
- Verify: `tests/mock_server/` (no production change to the Telegram API surface beyond editMessageText/send_message/delete_message — all already routed)
- Verify: `tests/libs/middleware/test_content_filter_drift.py` (the 20×3 normalizer + 2 QA rules are UNCHANGED — must still pass)

- [ ] **Step 1: Confirm no new Telegram method is called by production**

Run: `grep -rn "bot\.\(send_message_draft\|[a-z_]*\)" qa/ potential/flows/ libs/services/claude_runner.py | grep -oE "bot\.[a-z_]+" | sort -u`
Expected: only `bot.send_message`, `bot.edit_message_text`, `bot.delete_message(s)`, `bot.edit_message_reply_markup` — all already supported by the mock (`tests/mock_server/methods/messages.py`). `send_message_draft` no longer called by production.

- [ ] **Step 2: Run the mock-server self-tests + content-filter drift-lock**

Run: `pytest tests/mock_server/ tests/libs/middleware/test_content_filter_drift.py -q`
Expected: PASS (the draft mock route stays, harmlessly unused; the drift-lock count of 60 normalizer + 2 QA content rules is unchanged).

- [ ] **Step 3: `/mock-sync` (verification command)**

Run the `/mock-sync` slash command; confirm it reports no drift (the editMessageText animation + placeholder send/delete are already covered). Fix anything it flags.

- [ ] **Step 4: Full suite green**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/qa/ -q` → PASS. Record the new count.

- [ ] **Step 5: Commit (only if anything changed)**

```bash
git add -A tests/mock_server/
git commit -m "test(mock): verify editMessageText animation parity post claude rework

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

## Task I: Spec sync (FINAL task of Execute) — manager + system PAIRS, logging events, English instruction `.md`, skill regen

Per CLAUDE.md SPEC SYNC + `.claude/rules/development-plan.md`. RE-REVIEW both specs first ("what outcome did we miss?"), then refresh to match shipped code 100%. Touch `docs/` ONLY (never `CLAUDE.md`/`.claude/rules/*`). Build/refresh every RU/UZ table from code (grep the feature's `_t(ru=…, uz=…)` — doubles as a drift audit). All English prose; Cyrillic ONLY inside RU/UZ tables / labeled domain-data sections.

- [ ] **Step 1: Re-review — outcome coverage checklist**

Confirm every terminal path has a spec line: success, infra banner (overload/rate/auth/credit/timeout), surface catch-all banner (QA "ask again" / normalizer "try again or Cancel"), empty answer, idle-timeout kill, >4096 split, placeholder-send-fail, retry/compacting on the placeholder, /start mid-answer, restart mid-answer.

- [ ] **Step 2: `docs/qa/assistant.md` (MANAGER → Skill)**

Rewrite for: waiting animation (rotating phrases ~1.5 s), ONE formatted answer (no live typing), the "couldn't answer — ask again" banner, short-vs-detailed answer behaviour, memory = within-visit only (cleared on tab-leave). English prose + English mock-ups; every RU/UZ on-screen string ONLY in the «Все строки (RU / UZ)» table (UZ verbatim from `QATemplates` + `claude_banners` + `waiting_phrases`). ≤500 lines, self-contained.

- [ ] **Step 3: `docs/qa/system/assistant-claude.md` (SYSTEM = `qa-assistant/CLAUDE.md` source) — English cleanup (§8.1)**

Add answer-length guidance (normal 5–8 sentences; "подробно" → ≤~25, short bullets, may split into 2 messages — in the manager's language); remove streaming-era wording; dead-end → banner. Convert the 15 Cyrillic instruction/header lines to English; move the two RU/UZ refusal OUTPUT strings into a clearly-labeled bilingual strings block. Keep the matching runtime rule (reply in manager's language, labels from «Все строки», mock-ups dev-reference only).

- [ ] **Step 4: `docs/qa/system/claude-code-errors-and-compaction.md` (SYSTEM — MAJOR rewrite)**

Replace streaming-era scenarios (sendMessageDraft, thinking-deltas, draft-HTML-fallback) with: one placeholder message + animation, idle-timeout 120 s (not 60), kill-on-hang, process-per-question, dead-end-always-logged. **Fix stale #9**: code SPLITS by paragraph into multiple messages (`send_llm_text`), never truncates → correct "truncate to 4096" → "splits, never truncates". Keep #2 `api_retry` / #3 `compact_boundary` (still emitted, shown on the placeholder).

- [ ] **Step 5: `docs/potential/llm-normalization.md` (MANAGER → Skill)**

Opus 4.8 for all normalization; one message + animation; the normalizer banner with «Отмена»; memory across corrections within one normalization, cleared on save/cancel/new-entry. Refresh the RU/UZ table from `NormalizerBannerTemplates` + `FlowPrompts` + `ActionPrompts` + `waiting_phrases`.

- [ ] **Step 6: `docs/potential/system/llm-normalization.md` (SYSTEM)**

Process-per-question; Redis/FSM full-history + current-text anchor; idle-timeout; file moves (`potential/flows/text_input_cli.py`, `potential/middleware/normalizer_kill.py`); `model=opus` both tiers; rename `claude_streaming`→`claude_runner`/`claude_banners`; update the Screens↔files table. Keep the 20×3 busy-state machine + OUTPUT-LANGUAGE/translate-turn description.

- [ ] **Step 7: `docs/potential/system/normalizer/potential-normalizer-claude.md` (SYSTEM)**

One-line additions: the normalizer reads the FULL correction history but edits the **«ТЕКУЩИЙ ТЕКСТ (правим его): …»** anchor (never an old draft); stay terse. Confirm the §8.1 carve-out: the forbidden-filler RU list + glossary/examples stay as labeled DATA sections; instruction prose English.

- [ ] **Step 8: `docs/logging-events.md` + `docs/potential/system/logging-events.md`**

New/changed events: `claude_process_finished` (per-question exit), `claude_process_stream_timeout` meaning = idle window elapsed + `idle_s` field, `claude_placeholder_send_failed`, `claude_surface_left`, `qa_empty_answer`. Keep `claude_process_started`/`_stream_end`/`qa_answer_sent`/`qa_claude_error`/`normalizer_claude_error`. Note: EVERY dead-end now logs (the old silent-return gap is closed).

- [ ] **Step 9: Regenerate skills + run the docs drift-lock**

Run: `bash scripts/setup_qa_assistant.sh` (idempotent; regenerates `qa-assistant/.claude/skills/*` from `docs/{call,potential}/*.md` non-recursive; `system/` never copied; `docs/qa/assistant.md` is the assistant's self-description, NOT a skill — `SKILL_PROJECTS=(call potential)` unchanged).
Run: `pytest tests/libs/docs/ -q`
Expected: PASS — no Cyrillic outside RU/UZ tables / labeled data sections; the two new banners + any new phrase strings present in the matching tables.

- [ ] **Step 10: Full suite + commit**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/qa/ -q` → PASS
```bash
git add -A docs/ qa-assistant/
git commit -m "docs(claude): spec sync — process-per-question, Opus 4.8, one-message+animation, idle-timeout, Redis memory; English instruction files; skill regen

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

## Task J: Phase completion

- [ ] **Step 1: Remove the backlog row**

Delete the `Claude CLI rework …` row from the `### infra` table in `.claude/rules/development-plan.md` (the ONLY allowed touch on that file — `.claude/rules/development-plan.md` § "Phase completion").

- [ ] **Step 2: Commit**

```bash
git add .claude/rules/development-plan.md
git commit -m "config: remove completed claude-cli-rework phase from backlog

Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

- [ ] **Step 3: Handoff to post-work**

Output the handoff: post-work runs in a fresh session, strict order `/lint → /test-quality → /audit → /pr-review-toolkit:review-pr → /commit` (subagents allowed ONLY in review-pr). NOT deployed (master only) until the pre-deploy gate.

---

## Architecture decisions (resolved at plan step — design §13 open items)

1. **Self-healing lock (§2.5) — final shape.** The busy gate is the FSM flag set SYNCHRONOUSLY before the runner spawns (closes the spawn-race the design warns about); the content-filter enforces it. The self-heal is: (a) `finally` guarded-reset in both surfaces frees the lock on success/error/crash/cancel; (b) the ENTRY `leave_claude_surface` (QA tab enter + normalizer first input) is the catch-all that recovers a stranded flag after a crash/restart; (c) `/start` cancels the in-flight runner + resets the shared FSM. We do NOT add a liveness predicate inside the global `ContentFilterMiddleware` (avoids over-touching libs core + the drift-lock); process-per-question + the `finally` make a genuinely stuck busy state unreachable except across a crash, which entry-cleanup / `/start` recover. `_pending` set→`dict[tid,Task]` + `cancel_pending` give the per-tid cancel that §2.5's "is_alive/pending-task self-heal" refers to.

2. **`/start` global cleanup — boundary-safe simplification of §4.1.** Because process-per-question leaves no long-lived process, "stop ALL managers + clear BOTH memories" reduces to `cancel_pending(tid)` (its `send()` `finally`, reached via `aclosing`, reaps the one in-flight process) + `state.set_state(None)` (frees the shared FSM busy flag + clears the normalizer's FSM history). QA Redis history is cleared at the next QA entry (the §4.1 catch-all). This needs ONLY `libs.services.claude_runner.cancel_pending` in `call_bot` — NO `qa`/`potential` import, honouring the monorepo boundary. No new `ClaudeSurfaceCleaner` registry is introduced.

3. **>4096 answers (§12.2).** `run_once` deletes the placeholder uniformly; the caller sends the answer via `send_llm_text`, which already splits by paragraph into N messages. No "first-chunk-in-placeholder" special case.

4. **Idle-timeout expression.** Per-read `await asyncio.wait_for(proc.stdout.readline(), _STREAM_IDLE_TIMEOUT)` in a `while` loop (not `asyncio.timeout().reschedule()`); each readline gets a fresh 120 s window; tests patch the module constant to a small value (no real sleep beyond modeled stream gaps).

5. **Soft caps (§13).** Assistant: 20 pairs / 6000 chars (`_MAX_PAIRS`/`_MAX_CHARS`). Normalizer: 8 steps / 3500 chars. History TTL: 7 days (matches the FSM `RedisStorage` safety net). Animation cadence: 1.5 s (`_ANIM_INTERVAL`).

6. **Banner split.** Shared infra categories (overload/rate/auth/credit/timeout) → `ClaudeBannerTemplates` text via `classify_error`; the generic `unknown` catch-all → the surface-specific banner (`QATemplates.could_not_answer` / `NormalizerBannerTemplates.could_not_process`). Severity routing (serious→error topic) is unchanged; `unknown` stays serious.

## Self-review (writing-plans checklist)

- **Spec coverage:** every design §2.x decision maps to a task — process-per-question + idle (A), one-message+animation (B), banners rename (C), file move + Redis history + anchor + Opus-safe banner (D), QA finally/self-heal/history (E), Opus model (F), unified cleanup + /start (G), mock-parity (H), spec sync + English + skill regen + logging events (I), completion (J). Edge cases §12.1–17 are covered by A/B/E/G + the spec tasks.
- **Placeholder scan:** no TBD/TODO; every code step shows the code; mechanical bulk uses explicit scripted `sed` + a verify grep.
- **Type consistency:** `run_once(bot, chat_id, process_manager, prompt) -> tuple[str, str|None]`, `leave_claude_surface(tid, managers, *, after)`, `cancel_pending(tid)`, `fire_and_forget_stream(coro, *, tid, name)`, `_pending: dict[int, Task]`, `ClaudeBannerTemplates`, `_STREAM_IDLE_TIMEOUT`, `add_pair`/`get_pairs`/`build_qa_prompt`, `MODEL_OPUS` — used identically across tasks.
