# Claude SDK Redis-memory + normalizer error/✏️ UX — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task in MAIN CONTEXT (subagents FORBIDDEN per CLAUDE.md cycle rules). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the hand-built `(q, a)` / chronology prompt-fed memory with full-transcript memory via `claude-agent-sdk` + a Redis `SessionStore`, move the engine onto SDK `query()`, and ship the four owner UX decisions (retry `[✏️][◀]` on recoverable banners, ALL errors → error topic, two-phase animation with walking dots, uniform ✏️ rule incl. the ❓ screen).

**Architecture:** `ClaudeProcessManager.send()` keeps its public contract (async generator of `StreamEvent`s, kinds `{retry, compacting, end, error}` — drift-lock unchanged) but internally drives SDK `query()` with `session_store` + `resume`. Memory = Redis transcript mirror (SDK-owned writes) + our per-surface session pointer; deletion boundaries unchanged, executed by `clear_memory()` on the manager. Surfaces (`qa/`, `potential/`) only lose their history plumbing and gain banner keyboards.

**Tech Stack:** Python 3.13, claude-agent-sdk 0.2.95 (bundles CLI 2.1.170 as a self-contained ELF — no Node needed), redis-py async, aiogram 3.x, Dishka, structlog, pytest-asyncio + fakeredis.

**Design:** `docs/plans/2026-06-10-claude-sdk-memory-design.md` (read it first — this plan implements it 1:1 and resolves its §13).

---

## Read before executing — audit trail (MANDATORY)

Skills READ in main context at Plan (why):
1. `async-python-patterns` — SDK iterator consumption, per-read timeout, cancellation, Semaphore(2), aclosing, fire-and-forget set.
2. `error-handling-patterns` — resume-failure fallback, narrow excepts on SDK error types, log-or-raise.
3. `redis-patterns` — store keys/TTL, pipeline, UNLINK over DEL, scan_iter over KEYS, fakeredis tests.
4. `telegram-features` — editMessageText cadence/flood, callback keyboards, FSM, error matrix for the animator.
5. `structured-logging` — new events, contextvars attribution, capture_logs testing.
6. `python-testing-strategies` — AsyncMock at the SDK boundary, factory fixtures, AAA.
7. `python-layered-architecture` — adapter placement in `libs/services/`, Protocol boundary (SDK SessionStore).
8. `python-design-patterns` — Adapter pattern for RedisSessionStore, no needless classes.
9. `python-idioms` — new-code style.
10. `docker-patterns` — Dockerfile RUN-block removal, compose memory limits.
11. `test-quality` — drift-locks rewrite, mutation-resistant assertions.

Skills SKIPPED (proof):
- `postgres-patterns` — File Map has no SQL / migrations / repositories.
- `fastapi-patterns` — no API route touched.
- `docker-networking-images` — no network topology / image selection change (only a RUN-block delete + memory limit, covered by docker-patterns).
- `python-performance` — no data-structure/algorithmic hot path; concurrency is the async skill's domain; §9.1 perf constraints are "don't touch render paths" (verified: no render file in scope).

## Design §13 — resolutions (all code-verified against SDK 0.2.95 source)

| Open question | Resolution | Evidence |
|---|---|---|
| `api_retry` / `compact_boundary` arrival | Generic `SystemMessage(subtype="api_retry"\|"compact_boundary", data={...})` — the parser types only `task_*`, `mirror_error`, `hook_*` subtypes; everything else falls through to plain `SystemMessage`. `data` carries `attempt`/`max_retries` | `_internal/message_parser.py:188-244` |
| Idle-kill mechanics | Per-message `asyncio.timeout(120)` around `anext()` of the `query()` iterator; on timeout yield `error("timeout")` and return — `aclosing` closes the generator, the SDK's internal `finally: await query.close()` terminates the CLI subprocess. No interrupt API needed | `_internal/client.py:76-87, 228-230` |
| Bundled vs system CLI | **Bundled** (`cli_path=None` default). It is a self-contained ELF x86-64 binary (247 MB, no Node runtime) in site-packages — read-only-container compatible. DELETE the whole Node+npm RUN block from `deployment/Dockerfile` (nothing else uses node) | `file _bundled/claude` → ELF; Dockerfile:54-58 |
| `session_store_flush` | Keep default `"batched"` — flushes once per turn on the `result` message + on 500-entry/1 MiB overflow; in process-per-question use, flush completes before `query()` ends, so no lost tail | `types.py:1357-1367` |
| Translate turn | NO resume AND `session_store=None` — one new `remember: bool = True` kwarg on `send()`/`run_once()`; translate passes `False`. No garbage transcripts, no pointer churn (resolves §12.12 too) | design edge 7+12 |
| Redis keys + project_key | Transcript: `claude:tr:{surface}:{sid}:{subpath or '-'}`; pointer: `claude:sid:{surface}:{tid}`; `surface ∈ {qa, norm}` (both normalizer tiers share `norm` — same cwd/model). The SDK's `SessionKey.project_key` (sanitized-cwd) is IGNORED in key construction: surface already isolates consumers and the SDK's djb2-hash sanitization would make exact deletes impossible. Deletes use `scan_iter(match=f"claude:tr:{surface}:{sid}:*")` + UNLINK | `types.py:1276-1295`; redis-patterns #4/#5 |
| `ClassifiedError.severity` | **DELETE** — field, `ErrorSeverity`, `_SEVERITY`, `__post_init__` guard; `log_claude_error` always `logger.error`. Vestigial fields drift; the lifecycle drift-lock is rewritten to lock the new contract (every category → error) | design §2.5 |
| RAM cap | **BOTH** knobs: compose api limit 1024M → **2048M** AND module-level `asyncio.Semaphore(2)` held around the whole `query()` iteration (bounds concurrent CLI Node processes across all three managers; 3rd question queues a few seconds behind the animation) | design §9.1/§11 |
| `MirrorErrorMessage` surfacing | It arrives IN the `query()` message stream (typed `SystemMessage` subclass, subtype `"mirror_error"`, SDK-synthesized after 3 append retries). `send()` logs `claude_mirror_append_failed` at WARNING and does not yield | `message_parser.py:228-235`, `types.py:1114-1127` |
| `is_alive` | DELETE (zero production callers — only definition + one trivial test) | repo grep 2026-06-10 |
| Phase-flip signal (two-phase animation) | The emitted-kinds drift-lock MUST stay green with the SAME set `{retry, compacting, end, error}` → the `init` signal travels via a side-channel: `send(..., on_init: Callable[[], None] | None = None)`; `run_once` passes `started.set` of an `asyncio.Event` the animator watches. No new yielded kind | `tests/libs/services/test_claude_process_manager.py:372-381` |
| Stop semantics | `_processes: dict[tid, Process]` → `_active: set[int]` (tids inside `send()`); `stop`/`stop_background`/`stop_all` keep signatures (minus dead `expected` param) and delegate to `cancel_pending(tid)` — cancelling the runner task closes the generators, which reaps the subprocess. Import direction fix: `claude_runner`'s manager import becomes `TYPE_CHECKING`-only; manager imports `cancel_pending` at runtime | design §2.2 |
| Resume-failure detection | On a **resumed** attempt, ANY failure — SDK exception (`ClaudeSDKError` family) OR `ResultMessage.is_error` — triggers exactly ONE silent fresh retry + `claude_session_resume_failed` warning. On a fresh attempt, errors yield `error` events normally. Idle timeout is NOT a resume failure (model was slow, not the store) → straight to banner, no retry | design §2.1; claude-code-telegram precedent |

**Memory-deletion call map** (same boundaries, new payload — design §2.3): `clear_memory(tid)` lives on the manager (it owns the store). `leave_claude_surface` calls it for every passed manager → covers QA tab enter/leave + normalizer entry catch-all automatically. Explicit adds: `handle_confirm_callback` (after successful translate), `NormalizerKillMiddleware` (cancel at any point). `/start` stays lock-only (no edit to `call_bot`).

**Spec re-review («what result did we miss?»):** design §8 table checked against shipped behaviour — two additions found and folded into Task 12: (a) the QA manager spec must state that a *resume failure is invisible* (assistant may forget earlier turns of the visit but always answers); (b) the normalizer manager spec must state the busy screen sequence now has TWO phases and that ✏️ on a banner *keeps* everything already agreed (memory survives retry). Everything else in the table already covers every outcome.

## File map (locked)

| File | Change | Task |
|---|---|---|
| `pyproject.toml` / `uv.lock` | + `claude-agent-sdk` | 1 |
| `libs/services/redis_session_store.py` (NEW) | store adapter + pointer helpers | 2 |
| `tests/libs/services/test_redis_session_store.py` (NEW) | store tests | 2 |
| `libs/templates/claude_banners.py` | severity deletion | 3 |
| `libs/services/claude_process_manager.py` | SDK rewrite of `send()`; delete `parse_stream_line`/`start`/`is_alive`/`_STDOUT_LIMIT`; `_active` set; semaphore; `clear_memory` | 4 |
| `tests/libs/services/test_claude_process_manager.py` | rewrite to SDK boundary; emitted-kinds lock UNCHANGED | 4 |
| `libs/templates/waiting_phrases.py` | launch phrase + `with_dots` | 5 |
| `libs/services/claude_runner.py` | two-phase animation; `remember`/`on_init` passthrough; `leave_claude_surface` memory step | 5 |
| `tests/libs/services/test_claude_runner.py` | animation-phase tests; safety tests stay green | 5 |
| `qa/providers/qa_provider.py`, `potential/providers/normalizer.py` | wire stores into managers | 6 |
| `qa/features/qa_assistant/handlers/handler.py`, `qa/repositories/redis_qa_session.py` | delete pair store/feed; bare-question prompt | 7 |
| `tests/qa/...` (handler, repository, scenarios E2E) | update to SDK boundary | 7 |
| `potential/flows/text_input_cli.py` | delete chronology; entry trigger switch; banner keyboards; ❓ → `waiting_llm_review`; translate `remember=False`; confirm `clear_memory` | 8 |
| `potential/middleware/normalizer_kill.py` | + `clear_memory` on cancel | 8 |
| `tests/potential/flows/...` (4 files) | update + drift-lock rewrite | 8 |
| `libs/common/trim.py`, `tests/libs/common/test_trim.py` | DELETE (re-grep first) | 9 |
| `deployment/Dockerfile`, `deployment/compose.yaml` | drop Node block; api memory 2048M | 10 |
| `docs/logging-events.md`, `docs/potential/system/logging-events.md` | §6 events | 11 |
| `docs/qa/assistant.md`, `docs/qa/system/assistant-claude.md`, `docs/qa/system/claude-code-errors-and-compaction.md`, `docs/potential/llm-normalization.md`, `docs/potential/system/llm-normalization.md`, `docs/potential/system/normalizer/potential-normalizer-claude.md` | spec-pair sync — FINAL | 12 |

Test scope per task: `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/qa/` (the default trio + qa, since qa is touched).

---

### Task 1: Add the SDK dependency

**Files:** Modify `pyproject.toml` (via uv).

- [ ] **Step 1: Add dependency**

```bash
uv add claude-agent-sdk
```

- [ ] **Step 2: Verify import + bundled CLI**

```bash
uv run python -c "
import claude_agent_sdk, pathlib
from claude_agent_sdk import query, ClaudeAgentOptions, SessionKey
from claude_agent_sdk.types import SessionStore, SessionStoreEntry, MirrorErrorMessage
p = pathlib.Path(claude_agent_sdk.__file__).parent / '_bundled' / 'claude'
print(claude_agent_sdk.__name__, 'bundled CLI exists:', p.exists())
"
```
Expected: `claude_agent_sdk bundled CLI exists: True`

- [ ] **Step 3: Commit**

```bash
git add pyproject.toml uv.lock
git commit -m "build: add claude-agent-sdk (Agent SDK engine + SessionStore memory)"
```

---

### Task 2: `RedisSessionStore` — transcript adapter + session pointer

**Files:**
- Create: `libs/services/redis_session_store.py`
- Test: `tests/libs/services/test_redis_session_store.py`

One class per design file map: the SDK `SessionStore` duck-typed adapter (`append`/`load`/`delete`) PLUS the per-surface pointer helpers and the boundary cleaner `clear()`. No stamina (project rule error-handling §4: local Redis ops don't retry; the SDK additionally retries `append` 3× itself).

- [ ] **Step 1: Write the failing tests**

```python
# tests/libs/services/test_redis_session_store.py
from __future__ import annotations

from fakeredis.aioredis import FakeRedis

from libs.services.redis_session_store import RedisSessionStore, _TTL


def _store() -> tuple[RedisSessionStore, FakeRedis]:
    r = FakeRedis(decode_responses=True)
    return RedisSessionStore(r, surface="norm"), r


async def test_append_load_roundtrip() -> None:
    store, _ = _store()
    key = {"project_key": "ignored", "session_id": "sid-1"}
    entries = [{"type": "user", "uuid": "u1"}, {"type": "assistant", "uuid": "u2"}]
    await store.append(key, entries)
    assert await store.load(key) == entries


async def test_load_never_written_returns_none() -> None:
    store, _ = _store()
    assert await store.load({"project_key": "x", "session_id": "nope"}) is None


async def test_append_sets_and_refreshes_ttl() -> None:
    store, r = _store()
    key = {"project_key": "x", "session_id": "sid-1"}
    await store.append(key, [{"type": "user"}])
    ttl = await r.ttl("claude:tr:norm:sid-1:-")
    assert 0 < ttl <= _TTL


async def test_subpath_keys_are_separate() -> None:
    store, _ = _store()
    main = {"project_key": "x", "session_id": "sid-1"}
    sub = {"project_key": "x", "session_id": "sid-1", "subpath": "subagents/a-1"}
    await store.append(main, [{"type": "user", "n": 1}])
    await store.append(sub, [{"type": "user", "n": 2}])
    assert await store.load(main) == [{"type": "user", "n": 1}]
    assert await store.load(sub) == [{"type": "user", "n": 2}]


async def test_delete_removes_one_key() -> None:
    store, _ = _store()
    key = {"project_key": "x", "session_id": "sid-1"}
    await store.append(key, [{"type": "user"}])
    await store.delete(key)
    assert await store.load(key) is None


async def test_pointer_set_get_overwrite() -> None:
    store, r = _store()
    assert await store.get_pointer(42) is None
    await store.set_pointer(42, "sid-1")
    assert await store.get_pointer(42) == "sid-1"
    await store.set_pointer(42, "sid-2")  # rotation overwrite (design §2.1)
    assert await store.get_pointer(42) == "sid-2"
    assert 0 < await r.ttl("claude:sid:norm:42") <= _TTL


async def test_clear_deletes_pointer_and_all_transcripts_of_current_sid() -> None:
    store, _ = _store()
    await store.set_pointer(42, "sid-1")
    await store.append({"project_key": "x", "session_id": "sid-1"}, [{"type": "u"}])
    await store.append(
        {"project_key": "x", "session_id": "sid-1", "subpath": "subagents/a"},
        [{"type": "u"}],
    )
    await store.clear(42)
    assert await store.get_pointer(42) is None
    assert await store.load({"project_key": "x", "session_id": "sid-1"}) is None
    assert (
        await store.load(
            {"project_key": "x", "session_id": "sid-1", "subpath": "subagents/a"}
        )
        is None
    )


async def test_clear_without_pointer_is_noop() -> None:
    store, _ = _store()
    await store.clear(42)  # must not raise
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/libs/services/test_redis_session_store.py -v`
Expected: FAIL — `ModuleNotFoundError: libs.services.redis_session_store`

- [ ] **Step 3: Implement**

```python
# libs/services/redis_session_store.py
"""Redis adapter for the Agent SDK SessionStore + per-surface session pointer.

Transcript memory (design §2.1/§4): the SDK mirrors every transcript line here
(`append`, ~100 ms batches) and hydrates resume from here (`load`). Key =
`claude:tr:{surface}:{sid}:{subpath|-}` — the SDK's cwd-derived `project_key`
is deliberately IGNORED: `surface` already isolates consumers (qa | norm) and
keeps deletion exact, while the SDK's djb2-hash path sanitization would not.
Pointer = `claude:sid:{surface}:{tid}` — re-captured from every ResultMessage
and overwritten (session-id rotation defence). TTL 7 d on both, refreshed on
write, matching the FSM safety net. No stamina: local-Redis convention
(error-handling.md §4); the SDK additionally retries `append` batches itself.
"""

from __future__ import annotations

import json
from typing import Any

import redis.asyncio as redis
import structlog

logger = structlog.get_logger(__name__)

_TTL: int = 604_800  # 7 days


class RedisSessionStore:
    __slots__ = ("_redis", "surface")

    def __init__(self, r: redis.Redis, *, surface: str) -> None:
        self._redis = r
        self.surface = surface

    # -- SDK SessionStore protocol (duck-typed; append/load required) --------

    def _tr_key(self, key: dict[str, Any]) -> str:
        subpath = key.get("subpath") or "-"
        return f"claude:tr:{self.surface}:{key['session_id']}:{subpath}"

    async def append(self, key: dict[str, Any], entries: list[dict[str, Any]]) -> None:
        if not entries:
            return
        tr_key = self._tr_key(key)
        async with self._redis.pipeline(transaction=False) as pipe:
            pipe.rpush(tr_key, *(json.dumps(e) for e in entries))
            pipe.expire(tr_key, _TTL)
            await pipe.execute()
        logger.debug(
            "claude_transcript_appended",
            surface=self.surface,
            sid=key["session_id"],
            entries=len(entries),
        )

    async def load(self, key: dict[str, Any]) -> list[dict[str, Any]] | None:
        raw = await self._redis.lrange(self._tr_key(key), 0, -1)
        if not raw:
            return None
        logger.info(
            "claude_transcript_loaded",
            surface=self.surface,
            sid=key["session_id"],
            entries=len(raw),
        )
        return [json.loads(line) for line in raw]

    async def delete(self, key: dict[str, Any]) -> None:
        await self._redis.unlink(self._tr_key(key))

    # -- Per-surface session pointer (ours, not the SDK's) -------------------

    def _ptr_key(self, telegram_id: int) -> str:
        return f"claude:sid:{self.surface}:{telegram_id}"

    async def get_pointer(self, telegram_id: int) -> str | None:
        return await self._redis.get(self._ptr_key(telegram_id))

    async def set_pointer(self, telegram_id: int, session_id: str) -> None:
        await self._redis.set(self._ptr_key(telegram_id), session_id, ex=_TTL)

    async def clear(self, telegram_id: int) -> None:
        """Boundary cleanup (design §2.3): pointer + every transcript key of the
        pointer's CURRENT sid. Orphans of rotated sids expire by TTL (by design)."""
        sid = await self.get_pointer(telegram_id)
        await self._redis.unlink(self._ptr_key(telegram_id))
        if sid is None:
            return
        async for tr_key in self._redis.scan_iter(
            match=f"claude:tr:{self.surface}:{sid}:*", count=100
        ):
            await self._redis.unlink(tr_key)
        logger.info(
            "claude_session_cleared", surface=self.surface, tid=telegram_id, sid=sid
        )
```

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/libs/services/test_redis_session_store.py -v`
Expected: 8 PASS

- [ ] **Step 5: Commit**

```bash
git add libs/services/redis_session_store.py tests/libs/services/test_redis_session_store.py
git commit -m "feat(libs): RedisSessionStore — SDK transcript mirror + session pointer (design 2.1)"
```

---

### Task 3: Banners — delete severity routing (all errors → error topic)

**Files:**
- Modify: `libs/templates/claude_banners.py`
- Test: existing consumers' tests touched in Tasks 7/8; here only the banners' own behaviour.

- [ ] **Step 1: Write the failing test** (append to the file that currently locks severity — `tests/potential/flows/test_normalizer_lifecycle_driftlock.py` is rewritten in Task 8; the banners-level test lives wherever `classify_error` is unit-tested — `grep -rn "classify_error" tests/libs/` and add there; if none exists, create `tests/libs/templates/test_claude_banners.py`):

```python
# tests/libs/templates/test_claude_banners.py (create if absent)
from __future__ import annotations

import structlog.testing

from libs.templates.claude_banners import ClaudeBannerTemplates, log_claude_error


def test_classified_error_has_no_severity_field() -> None:
    classified = ClaudeBannerTemplates.classify_error("overloaded")
    assert not hasattr(classified, "severity")


def test_log_claude_error_always_logs_error_level() -> None:
    # Design §2.5: the transient/serious split is removed — EVERY category goes
    # to logger.error so TelegramErrorHandler forwards it to the error topic.
    for text in ("overloaded", "timeout", "rate limited", "usage limit",
                 "auth failed", "garbage"):
        classified = ClaudeBannerTemplates.classify_error(text)
        with structlog.testing.capture_logs() as logs:
            log_claude_error(classified, "x_event", tid=1)
        assert logs[0]["log_level"] == "error", classified.category
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/libs/templates/test_claude_banners.py -v`
Expected: FAIL — `ClassifiedError` has `severity`; `log_claude_error` logs warning for transient.

- [ ] **Step 3: Implement** — in `libs/templates/claude_banners.py`:
  - Delete `type ErrorSeverity`, the `_SEVERITY` dict, the `severity` field, `__post_init__`, and the severity mention in docstrings.
  - `ClassifiedError` becomes:

```python
@dataclass(frozen=True, slots=True)
class ClassifiedError:
    """Result of classifying a Claude-process error. Every category routes to
    logger.error → Telegram error topic (design §2.5: errors are rare, reaction
    speed wins); `category` stays as a log field."""

    text: str
    category: ErrorCategory

    @classmethod
    def of(cls, text: str, category: ErrorCategory) -> ClassifiedError:
        return cls(text=text, category=category)

    def banner_or(self, fallback: str) -> str:
        """The user banner: the category's shared text, or `fallback` when the
        error is unclassified (the surface's own «could not …» wording)."""
        return fallback if self.category == "unknown" else self.text


def log_claude_error(classified: ClassifiedError, event: str, **fields: object) -> None:
    """ONE choke point for Claude-error logging (design §2.5): always
    logger.error → TelegramErrorHandler → error topic. Kept as a helper so the
    routing rule cannot drift across the three Claude surfaces."""
    logger.error(event, category=classified.category, **fields)
```

  - `classify_error` body unchanged (it already builds via `.of(text, category)`).

- [ ] **Step 4: Run**

Run: `pytest tests/libs/templates/test_claude_banners.py -v`
Expected: PASS. Also run `pytest tests/potential/flows/test_normalizer_lifecycle_driftlock.py -v` — expected FAIL (severity locks) — that file is rewritten in Task 8; do NOT fix it here, note it stays red until Task 8. To keep the tree commit-green, rewrite ONLY the two severity tests of that file NOW (they lock deleted code):

```python
# tests/potential/flows/test_normalizer_lifecycle_driftlock.py — REPLACE
# test_severity_contract and test_cli_routes_log_level_by_severity with:

def test_all_categories_route_to_error_topic() -> None:
    # Design §2.5 (claude-sdk-memory): the transient/serious split is deleted —
    # log_claude_error is the ONE routing choke point and it is logger.error
    # unconditionally. Lock the absence of a level switch so a hand-rolled
    # warning branch cannot sneak back.
    banners_src = Path("libs/templates/claude_banners.py").read_text()
    assert "logger.error(event" in banners_src
    assert "logger.warning" not in banners_src
    assert "_SEVERITY" not in banners_src
    # Both CLI error branches still go through the choke point.
    assert _CLI_SRC.count("log_claude_error(") == 2
```

- [ ] **Step 5: Run the touched scope**

Run: `pytest tests/libs/templates/ tests/potential/flows/test_normalizer_lifecycle_driftlock.py -v`
Expected: PASS (remaining lifecycle locks — kill-middleware wiring, no-deliberate-kills — untouched and green).

- [ ] **Step 6: Commit**

```bash
git add libs/templates/claude_banners.py tests/libs/templates/test_claude_banners.py tests/potential/flows/test_normalizer_lifecycle_driftlock.py
git commit -m "feat(libs): all Claude errors route to the error topic — severity split deleted (design 2.5)"
```

---

### Task 4: Engine — `send()` onto SDK `query()`

**Files:**
- Modify: `libs/services/claude_process_manager.py` (full internal rewrite)
- Modify: `libs/services/claude_runner.py:20` (manager import → `TYPE_CHECKING`) — minimal touch now; the rest of runner changes in Task 5
- Test: `tests/libs/services/test_claude_process_manager.py` (rewrite)

Contract kept: `send(tid, question) -> AsyncGenerator[StreamEvent]`, kinds `{retry, compacting, end, error}`; `stop`/`stop_background`/`stop_all` signatures (minus `expected`); `StopReason`; log events `claude_process_started/finished/stream_timeout`. New: `remember`, `on_init`, `clear_memory`, resume/sid logic, `Semaphore(2)`.

- [ ] **Step 1: Break the import cycle first** — in `libs/services/claude_runner.py` move `from libs.services.claude_process_manager import ClaudeProcessManager` under `if TYPE_CHECKING:` (the name is annotation-only there; file already has `from __future__ import annotations`). Run `pytest tests/libs/services/ -x -q` — still green.

- [ ] **Step 2: Write the new engine tests** — REPLACE `tests/libs/services/test_claude_process_manager.py` wholesale. Tests that die with the old internals: all `parse_stream_line` tests, argv tests, `is_alive`, reap/`expected` tests. The new file (key tests in full; the fake SDK is the boundary — patch `libs.services.claude_process_manager.query`):

```python
# tests/libs/services/test_claude_process_manager.py — NEW CONTENT
from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

import structlog.testing

from libs.services.claude_process_manager import (
    MODEL_OPUS,
    ClaudeProcessManager,
    StreamEvent,
)
from libs.services.redis_session_store import RedisSessionStore
from fakeredis.aioredis import FakeRedis

# ---- fakes (build REAL SDK message types — the engine matches on them) ------

from claude_agent_sdk.types import (
    AssistantMessage,
    MirrorErrorMessage,
    ResultMessage,
    SystemMessage,
    TextBlock,
)


def _result(sid: str = "sid-1", *, is_error: bool = False, result: str | None = "ok",
            subtype: str = "success") -> ResultMessage:
    return ResultMessage(
        subtype=subtype, duration_ms=1, duration_api_ms=1, is_error=is_error,
        num_turns=1, session_id=sid, result=result,
    )


def _fake_query(messages: list[Any] | Exception):
    """Returns an async-generator factory mimicking claude_agent_sdk.query."""
    captured: dict[str, Any] = {}

    async def fake(*, prompt: str, options: Any):
        captured["prompt"], captured["options"] = prompt, options
        captured.setdefault("calls", []).append(options)
        if isinstance(messages, Exception):
            raise messages
        for m in messages:
            yield m

    return fake, captured


def _store() -> RedisSessionStore:
    return RedisSessionStore(FakeRedis(decode_responses=True), surface="norm")


async def _collect(mgr: ClaudeProcessManager, tid: int = 1, q: str = "hi",
                   **kw: Any) -> list[StreamEvent]:
    return [e async for e in mgr.send(tid, q, **kw)]


# ---- options mapping --------------------------------------------------------


async def test_options_map_model_cwd_turns_and_tools_empty() -> None:
    fake, cap = _fake_query([_result()])
    mgr = ClaudeProcessManager(cwd="/x", model=MODEL_OPUS)  # defaults: tools="", 3 turns
    with patch("libs.services.claude_process_manager.query", fake):
        await _collect(mgr)
    opts = cap["options"]
    assert opts.model == "opus" and str(opts.cwd) == "/x"
    assert opts.max_turns == 3 and opts.tools == []
    assert opts.max_buffer_size == 1024 * 1024


async def test_options_map_skill_tools_and_no_turn_cap() -> None:
    fake, cap = _fake_query([_result()])
    mgr = ClaudeProcessManager(cwd="/x", max_turns=None, tools="Skill")
    with patch("libs.services.claude_process_manager.query", fake):
        await _collect(mgr)
    assert cap["options"].tools == ["Skill"] and cap["options"].max_turns is None


# ---- happy path / event surface ----------------------------------------------


async def test_end_event_carries_result_text() -> None:
    fake, _ = _fake_query([
        AssistantMessage(content=[TextBlock(text="answer")], model="m"),
        _result(result="answer"),
    ])
    mgr = ClaudeProcessManager(cwd="/x")
    with patch("libs.services.claude_process_manager.query", fake):
        events = await _collect(mgr)
    assert events[-1] == StreamEvent(kind="end", text="answer")


async def test_assistant_text_is_fallback_when_result_field_empty() -> None:
    fake, _ = _fake_query([
        AssistantMessage(content=[TextBlock(text="from blocks")], model="m"),
        _result(result=None),
    ])
    mgr = ClaudeProcessManager(cwd="/x")
    with patch("libs.services.claude_process_manager.query", fake):
        events = await _collect(mgr)
    assert events[-1] == StreamEvent(kind="end", text="from blocks")


async def test_api_retry_and_compact_boundary_become_status_events() -> None:
    fake, _ = _fake_query([
        SystemMessage(subtype="api_retry", data={"attempt": 2, "max_retries": 10}),
        SystemMessage(subtype="compact_boundary", data={}),
        _result(),
    ])
    mgr = ClaudeProcessManager(cwd="/x")
    with patch("libs.services.claude_process_manager.query", fake):
        events = await _collect(mgr)
    assert events[0] == StreamEvent(kind="retry", text="2/10")
    assert events[1] == StreamEvent(kind="compacting", text="")


async def test_error_result_yields_error_event() -> None:
    fake, _ = _fake_query([_result(is_error=True, result=None,
                                   subtype="error_during_execution")])
    mgr = ClaudeProcessManager(cwd="/x")
    with patch("libs.services.claude_process_manager.query", fake):
        events = await _collect(mgr)
    assert events[-1].kind == "error"
    assert "error_during_execution" in events[-1].text


async def test_on_init_fires_on_init_system_message() -> None:
    fake, _ = _fake_query([SystemMessage(subtype="init", data={}), _result()])
    mgr = ClaudeProcessManager(cwd="/x")
    flag = asyncio.Event()
    with patch("libs.services.claude_process_manager.query", fake):
        await _collect(mgr, on_init=flag.set)
    assert flag.is_set()


async def test_mirror_error_logged_warning_not_yielded() -> None:
    fake, _ = _fake_query([
        MirrorErrorMessage(subtype="mirror_error", data={}, error="redis blip"),
        _result(),
    ])
    mgr = ClaudeProcessManager(cwd="/x")
    with patch("libs.services.claude_process_manager.query", fake), \
         structlog.testing.capture_logs() as logs:
        events = await _collect(mgr)
    assert [e.kind for e in events] == ["end"]
    assert any(
        log["event"] == "claude_mirror_append_failed"
        and log["log_level"] == "warning"
        for log in logs
    )


# ---- memory: resume / sid capture / fallback ---------------------------------


async def test_resume_passed_when_pointer_exists_and_store_wired() -> None:
    store = _store()
    await store.set_pointer(1, "sid-old")
    fake, cap = _fake_query([_result(sid="sid-new")])
    mgr = ClaudeProcessManager(cwd="/x", session_store=store)
    with patch("libs.services.claude_process_manager.query", fake):
        await _collect(mgr)
    assert cap["options"].resume == "sid-old"
    assert cap["options"].session_store is store
    assert await store.get_pointer(1) == "sid-new"  # re-captured + overwritten


async def test_fresh_session_when_no_pointer() -> None:
    fake, cap = _fake_query([_result(sid="sid-1")])
    store = _store()
    mgr = ClaudeProcessManager(cwd="/x", session_store=store)
    with patch("libs.services.claude_process_manager.query", fake):
        await _collect(mgr)
    assert cap["options"].resume is None
    assert await store.get_pointer(1) == "sid-1"


async def test_remember_false_disables_store_resume_and_pointer() -> None:
    store = _store()
    await store.set_pointer(1, "sid-old")
    fake, cap = _fake_query([_result(sid="sid-translate")])
    mgr = ClaudeProcessManager(cwd="/x", session_store=store)
    with patch("libs.services.claude_process_manager.query", fake):
        await _collect(mgr, remember=False)
    assert cap["options"].resume is None
    assert cap["options"].session_store is None
    assert await store.get_pointer(1) == "sid-old"  # untouched


async def test_resume_failure_retries_once_fresh_with_warning() -> None:
    store = _store()
    await store.set_pointer(1, "sid-bad")
    calls: list[Any] = []

    async def fake(*, prompt: str, options: Any):
        calls.append(options)
        if options.resume is not None:  # resumed attempt → CLI 400 (SDK issue #856)
            yield _result(sid="x", is_error=True, result="bad tool_use id")
            return
        yield _result(sid="sid-fresh", result="recovered")

    mgr = ClaudeProcessManager(cwd="/x", session_store=store)
    with patch("libs.services.claude_process_manager.query", fake), \
         structlog.testing.capture_logs() as logs:
        events = await _collect(mgr)
    assert [c.resume for c in calls] == ["sid-bad", None]
    assert events[-1] == StreamEvent(kind="end", text="recovered")
    assert any(
        log["event"] == "claude_session_resume_failed"
        and log["log_level"] == "warning"
        for log in logs
    )
    assert await store.get_pointer(1) == "sid-fresh"


async def test_fresh_attempt_error_yields_error_no_retry() -> None:
    calls: list[Any] = []

    async def fake(*, prompt: str, options: Any):
        calls.append(options)
        yield _result(is_error=True, result="credit limit reached")

    mgr = ClaudeProcessManager(cwd="/x", session_store=_store())
    with patch("libs.services.claude_process_manager.query", fake):
        events = await _collect(mgr)
    assert len(calls) == 1
    assert events[-1].kind == "error"


async def test_sdk_exception_on_resumed_attempt_falls_back_fresh() -> None:
    from claude_agent_sdk import ProcessError

    store = _store()
    await store.set_pointer(1, "sid-bad")
    calls: list[Any] = []

    async def fake(*, prompt: str, options: Any):
        calls.append(options)
        if options.resume is not None:
            raise ProcessError("resume blew up", exit_code=1)
        yield _result(sid="sid-fresh")

    mgr = ClaudeProcessManager(cwd="/x", session_store=store)
    with patch("libs.services.claude_process_manager.query", fake):
        events = await _collect(mgr)
    assert [c.resume for c in calls] == ["sid-bad", None]
    assert events[-1].kind == "end"


async def test_sdk_exception_on_fresh_attempt_yields_error() -> None:
    from claude_agent_sdk import CLIConnectionError

    fake, _ = _fake_query(CLIConnectionError("no CLI"))
    mgr = ClaudeProcessManager(cwd="/x")
    with patch("libs.services.claude_process_manager.query", fake):
        events = await _collect(mgr)
    assert events[-1].kind == "error"
    assert "no CLI" in events[-1].text


# ---- idle timeout -------------------------------------------------------------


async def test_idle_timeout_yields_timeout_error(monkeypatch) -> None:
    import libs.services.claude_process_manager as cpm

    monkeypatch.setattr(cpm, "_STREAM_IDLE_TIMEOUT", 0.05)

    async def fake(*, prompt: str, options: Any):
        yield SystemMessage(subtype="init", data={})
        await asyncio.sleep(10)  # silence → per-read deadline fires
        yield _result()

    mgr = ClaudeProcessManager(cwd="/x")
    with patch("libs.services.claude_process_manager.query", fake), \
         structlog.testing.capture_logs() as logs:
        events = await _collect(mgr)
    assert events[-1] == StreamEvent(kind="error", text="timeout")
    assert any(log["event"] == "claude_process_stream_timeout" for log in logs)


async def test_idle_timeout_on_resumed_session_does_not_retry(monkeypatch) -> None:
    # A slow model is NOT a resume failure — no second (paid) attempt.
    import libs.services.claude_process_manager as cpm

    monkeypatch.setattr(cpm, "_STREAM_IDLE_TIMEOUT", 0.05)
    store = _store()
    await store.set_pointer(1, "sid-old")
    calls: list[Any] = []

    async def fake(*, prompt: str, options: Any):
        calls.append(options)
        await asyncio.sleep(10)
        yield _result()

    mgr = ClaudeProcessManager(cwd="/x", session_store=store)
    with patch("libs.services.claude_process_manager.query", fake):
        events = await _collect(mgr)
    assert len(calls) == 1
    assert events[-1] == StreamEvent(kind="error", text="timeout")


# ---- stop semantics / cancellation --------------------------------------------


async def test_clear_memory_delegates_to_store() -> None:
    store = _store()
    await store.set_pointer(1, "sid-1")
    mgr = ClaudeProcessManager(cwd="/x", session_store=store)
    await mgr.clear_memory(1)
    assert await store.get_pointer(1) is None


async def test_clear_memory_without_store_is_noop() -> None:
    mgr = ClaudeProcessManager(cwd="/x")
    await mgr.clear_memory(1)  # must not raise


async def test_stop_cancels_active_runner_task() -> None:
    from libs.services.claude_runner import fire_and_forget_stream

    started = asyncio.Event()

    async def fake(*, prompt: str, options: Any):
        started.set()
        await asyncio.sleep(30)
        yield _result()

    mgr = ClaudeProcessManager(cwd="/x")

    async def consume() -> None:
        async for _ in mgr.send(1, "q"):
            pass

    with patch("libs.services.claude_process_manager.query", fake):
        fire_and_forget_stream(consume(), tid=1, name="t-stop")
        await asyncio.wait_for(started.wait(), 2)
        await mgr.stop(1)
        await asyncio.sleep(0)  # let cancellation land
        from libs.services.claude_runner import drain_pending_streams
        await drain_pending_streams()
    # tid no longer active → second stop is a no-op
    await mgr.stop(1)


async def test_semaphore_bounds_concurrent_queries() -> None:
    import libs.services.claude_process_manager as cpm

    running, peak = 0, 0
    gate = asyncio.Event()

    async def fake(*, prompt: str, options: Any):
        nonlocal running, peak
        running += 1
        peak = max(peak, running)
        await gate.wait()
        running -= 1
        yield _result()

    mgr = ClaudeProcessManager(cwd="/x")
    with patch("libs.services.claude_process_manager.query", fake):
        tasks = [asyncio.create_task(_collect(mgr, tid=t)) for t in (1, 2, 3)]
        await asyncio.sleep(0.05)
        assert peak <= cpm._QUERY_CONCURRENCY
        gate.set()
        await asyncio.gather(*tasks)
    assert peak == cpm._QUERY_CONCURRENCY  # the 3rd queued


# ---- drift-lock: emitted alphabet UNCHANGED ------------------------------------


def test_send_emits_only_status_and_terminal_kinds() -> None:
    # Drift-lock (post-work 5180d1ea, design §2.2: MUST stay green through the
    # SDK rewrite): consumers' if/elif chains silently DROP unknown kinds — a
    # refactor leaking a raw kind out of send() would lose data invisibly.
    src = Path("libs/services/claude_process_manager.py").read_text()
    emitted = set(re.findall(r'yield StreamEvent\(kind="(\w+)"', src))
    assert emitted == {"retry", "compacting", "end", "error"}


def test_is_alive_deleted() -> None:
    assert not hasattr(ClaudeProcessManager, "is_alive")
```

- [ ] **Step 3: Run to verify failure**

Run: `pytest tests/libs/services/test_claude_process_manager.py -v`
Expected: FAIL — `query`/`session_store` etc. unknown to current module.

- [ ] **Step 4: Rewrite `libs/services/claude_process_manager.py`** — full new content:

```python
from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncGenerator, Callable
from dataclasses import dataclass
from typing import Literal

import structlog
from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKError, query
from claude_agent_sdk.types import (
    AssistantMessage,
    MirrorErrorMessage,
    ResultMessage,
    SystemMessage,
    TextBlock,
)

from libs.services.redis_session_store import RedisSessionStore

logger = structlog.get_logger(__name__)

type _PublicKind = Literal["retry", "compacting", "error", "end"]

# Per-read idle deadline (design §2.2): each SDK message resets the window;
# fires ONLY on real silence. 120 s covers Opus thinking before its first token.
_STREAM_IDLE_TIMEOUT: float = 120.0

# stdout buffer for the SDK transport — the `result` frame carries the whole
# answer as one JSON line; the SDK default is too small for long Opus answers.
_MAX_BUFFER_SIZE: int = 1024 * 1024

# RAM cap (design §9.1/§11): each CLI is a ~200-400 MB process inside a 2 GiB
# cgroup — bound the fleet across ALL managers; the 3rd simultaneous question
# queues behind the waiting animation for a few seconds.
_QUERY_CONCURRENCY: int = 2
_QUERY_SEMAPHORE = asyncio.Semaphore(_QUERY_CONCURRENCY)

type ClaudeModel = Literal["sonnet", "opus"]
type StopReason = Literal["fresh_start", "confirm", "cancel", "error"]

MODEL_SONNET: ClaudeModel = "sonnet"
MODEL_OPUS: ClaudeModel = "opus"


@dataclass(frozen=True, slots=True)
class StreamEvent:
    kind: _PublicKind
    text: str


def _map_tools(tools: str) -> list[str] | dict[str, str]:
    """CLI `--tools` string → SDK `tools` option. Same contract as before:
    "" disables all, "default" enables the full preset, else a name list."""
    if not tools:
        return []
    if tools == "default":
        return {"type": "preset", "preset": "claude_code"}
    return [t.strip() for t in tools.split(",")]


class ClaudeProcessManager:
    __slots__ = (
        "_active",
        "_cwd",
        "_max_turns",
        "_model",
        "_pending_stops",
        "_store",
        "_tools",
    )

    def __init__(
        self,
        cwd: str,
        *,
        max_turns: int | None = 3,
        tools: str = "",
        model: ClaudeModel = MODEL_SONNET,
        session_store: RedisSessionStore | None = None,
    ) -> None:
        # `tools`: "" disables all tools (the eager-rules normalizer needs none),
        # "default" enables all, or a name list like "Skill". `max_turns=None`
        # drops the cap — required by the QA assistant's multi-turn Skills flow.
        # `session_store=None` → memory-less manager (no resume, no mirror).
        self._cwd = cwd
        self._max_turns = max_turns
        self._tools = tools
        self._model = model
        self._store = session_store
        self._active: set[int] = set()
        self._pending_stops: set[asyncio.Task[None]] = set()

    @property
    def session_store(self) -> RedisSessionStore | None:
        return self._store

    async def clear_memory(self, telegram_id: int) -> None:
        """Boundary deletion (design §2.3): transcript keys + session pointer."""
        if self._store is not None:
            await self._store.clear(telegram_id)

    async def stop(self, telegram_id: int, *, reason: StopReason | None = None) -> None:
        # Stop = cancel the in-flight runner task (design §2.2): its aclosing
        # chain closes our generator → the SDK generator → the SDK's internal
        # `finally: await query.close()` terminates the CLI subprocess.
        if telegram_id not in self._active:
            return
        from libs.services.claude_runner import cancel_pending

        cancel_pending(telegram_id)
        logger.info("claude_process_stopped", tid=telegram_id)
        if reason is not None:
            logger.info(
                "normalizer_process_killed",
                tid=telegram_id,
                model=self._model,
                reason=reason,
            )

    def _on_stop_done(self, task: asyncio.Task[None]) -> None:
        self._pending_stops.discard(task)
        if not task.cancelled() and task.exception() is not None:
            logger.exception("claude_process_stop_error", exc_info=task.exception())

    def stop_background(
        self, telegram_id: int, *, reason: StopReason | None = None
    ) -> None:
        task = asyncio.create_task(
            self.stop(telegram_id, reason=reason),
            name=f"claude-stop-{telegram_id}",
        )
        self._pending_stops.add(task)
        task.add_done_callback(self._on_stop_done)

    async def stop_all(self) -> None:
        for tid in list(self._active):
            await self.stop(tid)

    def _build_options(self, resume: str | None, *, remember: bool) -> ClaudeAgentOptions:
        return ClaudeAgentOptions(
            model=self._model,
            cwd=self._cwd,
            max_turns=self._max_turns,
            tools=_map_tools(self._tools),
            session_store=self._store if remember else None,
            resume=resume,
            max_buffer_size=_MAX_BUFFER_SIZE,
        )

    async def send(
        self,
        telegram_id: int,
        question: str,
        *,
        remember: bool = True,
        on_init: Callable[[], None] | None = None,
    ) -> AsyncGenerator[StreamEvent]:
        # Process-per-question on the SDK (design §2.2): query() spawns ONE CLI
        # subprocess per call and reaps it. Memory (design §2.1): pointer →
        # resume; sid re-captured from every ResultMessage and overwritten; ANY
        # failure of a resumed attempt → ONE silent fresh retry (warning log,
        # never a banner). `remember=False` (translate turn) = no store, no
        # resume, no pointer write — a self-contained one-shot.
        self._active.add(telegram_id)
        try:
            async with _QUERY_SEMAPHORE:
                resume_sid = (
                    await self._store.get_pointer(telegram_id)
                    if remember and self._store is not None
                    else None
                )
                logger.info(
                    "claude_process_started",
                    tid=telegram_id,
                    model=self._model,
                    resumed=resume_sid is not None,
                    sid=resume_sid,
                    question=question,
                )
                attempt_resume = resume_sid
                while True:  # at most 2 iterations: resumed attempt → fresh retry
                    answer = ""
                    retry_fresh_error: str | None = None
                    options = self._build_options(attempt_resume, remember=remember)
                    try:
                        async with contextlib.aclosing(
                            query(prompt=question, options=options)
                        ) as stream:
                            while True:
                                try:
                                    async with asyncio.timeout(_STREAM_IDLE_TIMEOUT):
                                        message = await anext(stream, None)
                                except TimeoutError:
                                    logger.warning(
                                        "claude_process_stream_timeout",
                                        tid=telegram_id,
                                        idle_s=_STREAM_IDLE_TIMEOUT,
                                    )
                                    # A slow model is NOT a resume failure —
                                    # no second (paid) attempt.
                                    yield StreamEvent(kind="error", text="timeout")
                                    return
                                if message is None:
                                    break  # stream ended without a result frame
                                match message:
                                    case MirrorErrorMessage() as m:
                                        # Non-fatal memory hole (design §12.11):
                                        # the turn is unaffected; a later resume
                                        # over a holey transcript falls into the
                                        # fresh-session fallback. Must be loud.
                                        logger.warning(
                                            "claude_mirror_append_failed",
                                            tid=telegram_id,
                                            error=m.error,
                                        )
                                    case SystemMessage(subtype="init"):
                                        if on_init is not None:
                                            on_init()
                                    case SystemMessage(
                                        subtype="api_retry", data=data
                                    ):
                                        attempt = data.get("attempt", "?")
                                        max_retries = data.get("max_retries", "?")
                                        yield StreamEvent(
                                            kind="retry",
                                            text=f"{attempt}/{max_retries}",
                                        )
                                    case SystemMessage(subtype="compact_boundary"):
                                        yield StreamEvent(kind="compacting", text="")
                                    case AssistantMessage(content=blocks):
                                        for block in blocks:
                                            if isinstance(block, TextBlock):
                                                answer = block.text or answer
                                    case ResultMessage() as result:
                                        if remember and self._store is not None:
                                            # Re-capture + overwrite EVERY turn
                                            # (design §2.1, rotation #12235).
                                            await self._store.set_pointer(
                                                telegram_id, result.session_id
                                            )
                                        if result.is_error:
                                            error_text = (
                                                result.result
                                                or result.subtype
                                                or "Unknown error"
                                            )
                                            if attempt_resume is not None:
                                                retry_fresh_error = error_text
                                                break
                                            logger.warning(
                                                "claude_process_stream_error",
                                                tid=telegram_id,
                                                error=error_text,
                                                api_error_status=result.api_error_status,
                                            )
                                            yield StreamEvent(
                                                kind="error", text=error_text
                                            )
                                            return
                                        final = result.result or answer
                                        logger.info(
                                            "claude_process_stream_end",
                                            tid=telegram_id,
                                            answer_len=len(final),
                                        )
                                        yield StreamEvent(kind="end", text=final)
                                        return
                                    case _:
                                        pass
                    except ClaudeSDKError as e:
                        if attempt_resume is not None:
                            retry_fresh_error = str(e)
                        else:
                            logger.warning(
                                "claude_process_stream_error",
                                tid=telegram_id,
                                error=str(e),
                            )
                            yield StreamEvent(kind="error", text=str(e))
                            return
                    if retry_fresh_error is not None:
                        # ANY failure of a resumed attempt → ONE silent fresh
                        # retry (design §2.1); never a banner for resume alone.
                        logger.warning(
                            "claude_session_resume_failed",
                            tid=telegram_id,
                            sid=attempt_resume,
                            error=retry_fresh_error,
                        )
                        attempt_resume = None
                        continue
                    # Stream closed with no ResultMessage — same contract as the
                    # old stdout-EOF branch: surface what we have.
                    logger.warning(
                        "claude_process_stdout_closed",
                        tid=telegram_id,
                        answer_len=len(answer),
                    )
                    yield StreamEvent(kind="end", text=answer)
                    return
        finally:
            self._active.discard(telegram_id)
            logger.info("claude_process_finished", tid=telegram_id)
```

  Notes for the implementer:
  - Status events (`retry`/`compacting`) are yielded LIVE while the stream runs — run_once edits the placeholder with them in real time, exactly as today. On a fresh retry after a resumed-attempt failure, already-shown status banners are correct leftovers (matches today's behaviour).
  - The `break` out of the read loop on a resumed-attempt error exits the inner `aclosing` block → the SDK generator closes → the CLI subprocess is reaped BEFORE the fresh attempt spawns.
  - `OSError, ValueError` handling in `run_once` stays valid: `ClaudeSDKError` covers SDK failures; spawn-level `OSError` propagates to run_once's existing except.
  - DELETED: `parse_stream_line`, `_RawKind`, `_STDOUT_LIMIT`, `start()`, `is_alive()`, the `expected` params, `_processes`.

- [ ] **Step 5: Run engine tests**

Run: `pytest tests/libs/services/ -v`
Expected: all PASS (including the unchanged emitted-kinds drift-lock and the untouched runner tests).

- [ ] **Step 6: Fix collateral compile errors NOW** — `leave_claude_surface` still calls `manager.stop_background(tid)` (works), kill middleware passes `reason="cancel"` (works). QA `on_shutdown` calls `stop_all` (works). The argv/`start()` users were tests only. Run the wider scope:

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/qa/ -x -q`
Expected: failures ONLY in surface tests that still assert old prompt-feeding (qa handler `test_history_is_fed_into_prompt`, normalizer history tests, qa E2E) — those are Tasks 7/8. If `tests/qa/services/test_qa_process_manager.py` asserts argv/`start()`, rewrite its assertions now to the options mapping (same pattern as `test_options_map_skill_tools_and_no_turn_cap`).

- [ ] **Step 7: Commit**

```bash
git add libs/services/claude_process_manager.py libs/services/claude_runner.py tests/libs/services/test_claude_process_manager.py tests/qa/services/test_qa_process_manager.py
git commit -m "feat(libs): engine onto Agent SDK query() — Redis resume, sid re-capture, fresh-retry fallback, Semaphore(2) (design 2.1/2.2)"
```

---

### Task 5: Runner — two-phase animation + memory-aware cleanup

**Files:**
- Modify: `libs/templates/waiting_phrases.py`
- Modify: `libs/services/claude_runner.py`
- Test: `tests/libs/services/test_claude_runner.py` (add; keep existing safety tests untouched)

- [ ] **Step 1: Write failing tests** (append to `tests/libs/services/test_claude_runner.py`):

```python
from libs.templates.waiting_phrases import get_launch_phrase, with_dots


def test_with_dots_cycles_one_to_three() -> None:
    assert with_dots("x", 0) == "x."
    assert with_dots("x", 1) == "x.."
    assert with_dots("x", 2) == "x..."
    assert with_dots("x", 3) == "x."


def test_launch_phrase_uz_branch() -> None:
    from libs.i18n import _lang_var

    token = _lang_var.set("uz")
    try:
        assert get_launch_phrase() == "⏳ Ishga tushyapman"
    finally:
        _lang_var.reset(token)
    assert get_launch_phrase() == "⏳ Запускаюсь"


async def test_animation_phase1_until_init_then_phrases(monkeypatch) -> None:
    # Faked clock: capture the texts the animator edits; init flips the phase.
    import libs.services.claude_runner as cr

    edits: list[str] = []
    sleeps: list[float] = []
    started = asyncio.Event()

    async def fake_sleep(s: float) -> None:
        sleeps.append(s)
        if len(sleeps) == 3:  # flip to phase 2 after 3 ticks
            started.set()
        if len(sleeps) > 6:
            raise asyncio.CancelledError

    bot = AsyncMock()

    async def record_edit(**kw: Any) -> None:
        edits.append(kw["text"])

    bot.edit_message_text.side_effect = record_edit
    monkeypatch.setattr(cr.asyncio, "sleep", fake_sleep)
    with contextlib.suppress(asyncio.CancelledError):
        await cr._animate(bot, 1, 10, started)
    launch = get_launch_phrase()
    # Ticks 1-3: launch phrase + walking dots; ticks 4+: thinking phrases.
    assert edits[0] == f"{launch}.."      # tick 1
    assert edits[1] == f"{launch}..."     # tick 2
    assert edits[2].startswith(launch) is False  # phase 2 — a thinking phrase
    assert all(e.endswith((".", "..", "...")) for e in edits)
    assert sleeps[0] == cr._ANIM_INTERVAL  # cadence unchanged: 1.5 s


async def test_run_once_passes_remember_and_on_init(monkeypatch) -> None:
    import libs.services.claude_runner as cr

    bot = AsyncMock()
    bot.send_message.return_value = SimpleNamespace(message_id=10)
    captured: dict[str, Any] = {}

    async def fake_send(tid: int, prompt: str, **kw: Any):
        captured.update(kw)
        yield SimpleNamespace(kind="end", text="ok")

    pm = AsyncMock()
    pm.send = fake_send
    answer, err = await cr.run_once(bot, 1, pm, "q", remember=False)
    assert answer == "ok" and err is None
    assert captured["remember"] is False
    assert callable(captured["on_init"])


async def test_leave_claude_surface_clears_manager_memory() -> None:
    from libs.services.claude_runner import leave_claude_surface

    pm = AsyncMock()
    await leave_claude_surface(7, (pm,))
    pm.clear_memory.assert_awaited_once_with(7)
```

(Needed imports at top of the test file: `asyncio`, `contextlib`, `from types import SimpleNamespace`, `from typing import Any`, `from unittest.mock import AsyncMock` — merge with existing imports.)

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/libs/services/test_claude_runner.py -v`
Expected: new tests FAIL (`get_launch_phrase` missing, `_animate` signature, etc.); existing tests PASS.

- [ ] **Step 3: Implement** — `libs/templates/waiting_phrases.py` additions:

```python
def get_launch_phrase() -> str:
    """Phase-1 animation text (design §2.7): honest «starting up» until the SDK
    init message arrives, then the thinking phrases take over."""
    return _t(ru="⏳ Запускаюсь", uz="⏳ Ishga tushyapman")


def with_dots(text: str, tick: int) -> str:
    """Walking-dots suffix: `.` → `..` → `...` cycling with the tick counter."""
    return f"{text}{'.' * (tick % 3 + 1)}"
```

  `libs/services/claude_runner.py` changes:

```python
from libs.templates.waiting_phrases import get_launch_phrase, get_random_phrase, with_dots

# _animate — REPLACE:
async def _animate(
    bot: Bot, chat_id: int, message_id: int, started: asyncio.Event
) -> None:
    """Two-phase waiting animation (design §2.7). Phase 1 (until the SDK `init`
    arrives → `started` set by run_once's on_init): «⏳ Запускаюсь» + walking
    dots. Phase 2: the bilingual thinking phrases; dots walk every 1.5 s tick,
    the phrase advances every 4th tick. Cosmetic task — on any non-suppressed
    TelegramAPIError it stops animating and returns (never a stored exception
    that destroys a received answer)."""
    tick = 0
    phrase = get_random_phrase()
    while True:
        await asyncio.sleep(_ANIM_INTERVAL)
        tick += 1
        if not started.is_set():
            text = with_dots(get_launch_phrase(), tick)
        else:
            if tick % 4 == 0:
                phrase = get_random_phrase()
            text = with_dots(phrase, tick)
        try:
            await bot.edit_message_text(
                chat_id=chat_id, message_id=message_id, text=text, parse_mode=None
            )
        except _TG_EDIT_ERRORS:
            continue
        except TelegramAPIError as e:
            logger.warning("claude_anim_edit_failed", tid=chat_id, error=str(e))
            return


# run_once — signature + placeholder + anim wiring + send call change:
async def run_once(
    bot: Bot,
    chat_id: int,
    process_manager: ClaudeProcessManager,
    prompt: str,
    *,
    remember: bool = True,
) -> tuple[str, str | None]:
    ...
    started = asyncio.Event()
    try:
        placeholder = await bot.send_message(
            chat_id, with_dots(get_launch_phrase(), 0), parse_mode=None
        )
    except TelegramForbiddenError as e:
        ...  # unchanged
    anim = asyncio.create_task(
        _animate(bot, chat_id, placeholder.message_id, started),
        name=f"claude-anim-{chat_id}",
    )
    ...
        async with contextlib.aclosing(
            process_manager.send(chat_id, prompt, remember=remember, on_init=started.set)
        ) as stream:
    ...  # event loop body, except (OSError, ValueError), and the finally
         # ordering (cancel anim → await swallowing ANY exception → delete
         # placeholder) stay EXACTLY as they are — tests lock them.


# leave_claude_surface — add the memory step (design §2.3):
async def leave_claude_surface(
    tid: int,
    managers: tuple[ClaudeProcessManager, ...],
    *,
    after: Callable[[], Awaitable[Any]] | None = None,
) -> None:
    """... (docstring: add 'deletes each manager's transcript+pointer memory')"""
    cancel_pending(tid)
    for manager in managers:
        manager.stop_background(tid)
    for manager in managers:
        await manager.clear_memory(tid)
    if after is not None:
        await after()
    logger.info("claude_surface_left", tid=tid)
```

- [ ] **Step 4: Run**

Run: `pytest tests/libs/services/test_claude_runner.py -v`
Expected: ALL pass — including the untouched safety invariants (`test_anim_edit_failure_does_not_destroy_answer`, `test_run_once_error_path_still_deletes_placeholder`, retry/compacting banner tests).

- [ ] **Step 5: Commit**

```bash
git add libs/templates/waiting_phrases.py libs/services/claude_runner.py tests/libs/services/test_claude_runner.py
git commit -m "feat(libs): two-phase waiting animation with walking dots + memory-aware surface cleanup (design 2.3/2.7)"
```

---

### Task 6: Providers — wire stores into the three managers

**Files:**
- Modify: `qa/providers/qa_provider.py`, `potential/providers/normalizer.py`
- Test: `tests/qa/services/test_qa_tab_service.py` runs as-is; add provider wiring assertions where provider tests exist (`grep -rn "QAProvider\|NormalizerProvider" tests/` and extend the existing wiring test if present, else rely on E2E DI boot).

- [ ] **Step 1: Implement** — `qa/providers/qa_provider.py`:

```python
from libs.services.redis_session_store import RedisSessionStore

    @provide(scope=Scope.APP)
    def process_manager(self, settings: Settings, r: redis.Redis) -> ClaudeProcessManager:
        # ... existing comment ...
        return ClaudeProcessManager(
            cwd=settings.qa_project_path,
            max_turns=None,
            tools="Skill",
            session_store=RedisSessionStore(r, surface="qa"),
        )
```

  `potential/providers/normalizer.py` — both providers gain `r: redis.Redis` in the provide signature and pass `session_store=RedisSessionStore(r, surface="norm")` (import at top: `import redis.asyncio as redis`, `from libs.services.redis_session_store import RedisSessionStore`). Both tiers share surface `norm` deliberately — same cwd, same Opus model, one memory per manager-person.

- [ ] **Step 2: Run DI-touching scopes**

Run: `pytest tests/qa/ tests/potential/ -x -q`
Expected: no NEW failures beyond the known Task-7/8 prompt-feeding tests.

- [ ] **Step 3: Commit**

```bash
git add qa/providers/qa_provider.py potential/providers/normalizer.py
git commit -m "feat(di): wire RedisSessionStore into all three Claude managers (qa + 2 normalizer tiers)"
```

---

### Task 7: QA surface — delete pair memory, bare-question prompt

**Files:**
- Modify: `qa/features/qa_assistant/handlers/handler.py`, `qa/repositories/redis_qa_session.py`
- Test: `tests/qa/features/qa_assistant/handlers/test_handler.py`, `tests/qa/repositories/test_redis_qa_session.py`, `tests/qa/scenarios/test_qa_assistant_e2e.py`

- [ ] **Step 1: Update tests first (they define the new contract):**
  - `test_handler.py`: DELETE `test_build_qa_prompt_no_history_is_bare_question`, `test_build_qa_prompt_with_history_carries_dialogue`, `test_history_is_fed_into_prompt`. ADD:

```python
async def test_prompt_is_bare_question_memory_is_sdk_side() -> None:
    # Design §2.1: continuity is native session memory now — the prompt carries
    # ONLY the new question, never a dialogue preamble.
    captured: list[str] = []

    async def fake_run_once(bot: Any, tid: int, pm: Any, prompt: str, **kw: Any):
        captured.append(prompt)
        return "answer", None

    # (reuse the file's existing fixture pattern for on_question_logic; patch
    # qa.features.qa_assistant.handlers.handler.run_once with fake_run_once)
    ...
    assert captured == ["вопрос менеджера"]
    assert "ПРЕДЫДУЩИЙ ДИАЛОГ" not in captured[0]
```

   (Write it concretely against the file's existing fixtures — every current test there builds `on_question_logic(telegram_id=..., question=..., bot=AsyncMock(), process_manager=AsyncMock(), qa_session=AsyncMock(), state=AsyncMock())` with `patch("...handler.run_once")`; mirror that arrangement.)
  - Also in every remaining handler test: drop `qa_session.add_pair` / `get_pairs` arrangement+assertions (AsyncMock tolerates absent methods only if not spec'd — they use plain AsyncMock, so just remove the assertions).
  - `test_redis_qa_session.py`: delete pair/trim tests; keep msg_ids + clear tests; `clear` now unlinks only msg_ids (history key is gone):

```python
async def test_clear_removes_msg_ids() -> None:
    r = FakeRedis(decode_responses=True)
    s = RedisQASession(r)
    await s.add_msg_id(1, 10)
    await s.clear(1)
    assert await s.get_msg_ids(1) == []
```

  - E2E `test_qa_assistant_e2e.py::test_qa_question_answer_and_memory_chain`: rewrite expectations — both prompts are bare questions:

```python
    assert fake.prompts[0] == question_1
    assert fake.prompts[1] == question_2          # no dialogue block — SDK memory
    assert "ПРЕДЫДУЩИЙ ДИАЛОГ" not in fake.prompts[1]
```

   (Whatever `fake` captures send/run_once prompts through — keep the harness, change only the assertions. The memory mechanism itself is unit-locked in Task 4; at the mocked-manager E2E boundary it is invisible by design.)

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/qa/ -x -q`
Expected: FAIL — handler still builds the dialogue prompt.

- [ ] **Step 3: Implement:**
  - `handler.py`: delete `build_qa_prompt`; in `on_question_logic` delete the `get_pairs` call and pass `question` straight to `run_once`; delete the `add_pair` call after the answer. Imports cleanup.
  - `redis_qa_session.py`: delete `add_pair`, `get_pairs`, `_trim_pairs`, `_HISTORY_TTL`, `_MAX_PAIRS`, `_MAX_CHARS`, the `trim_oldest` import; `clear()` unlinks only `msg_ids`.

- [ ] **Step 4: Run**

Run: `pytest tests/qa/ -v`
Expected: PASS (E2E included — `xdist_group` rules apply, run module alone if the group flakes: known pre-existing).

- [ ] **Step 5: Commit**

```bash
git add qa/ tests/qa/
git commit -m "feat(qa): assistant memory = SDK session store — (q,a) pair plumbing deleted (design 3.1)"
```

---

### Task 8: Normalizer surface — chronology deletion + banner `[✏️][◀]` + ❓ → review

**Files:**
- Modify: `potential/flows/text_input_cli.py`, `potential/middleware/normalizer_kill.py`
- Test: `tests/potential/flows/test_text_input_cli.py`, `tests/potential/flows/test_normalizer_history_prompt.py` (replace), `tests/potential/flows/test_normalizer_lifecycle_driftlock.py` (already part-rewritten in Task 3)

- [ ] **Step 1: Write/replace the failing tests.**
  Replace `test_normalizer_history_prompt.py` with `test_normalizer_prompt.py`:

```python
# tests/potential/flows/test_normalizer_prompt.py
from __future__ import annotations

from potential.flows.text_input_cli import _build_normalizer_prompt


def test_first_input_plain_context() -> None:
    p = _build_normalizer_prompt(
        event_context="ctx", existing_text=None, raw_text="t", last_normalized=""
    )
    assert p == "КОНТЕКСТ: ctx\nВВОД: t"


def test_first_input_treatment_supplement() -> None:
    p = _build_normalizer_prompt(
        event_context="ctx", existing_text="old", raw_text="t", last_normalized=""
    )
    assert p.startswith("ДЕЙСТВИЕ: дополнение лечения\nТЕКУЩЕЕ ЛЕЧЕНИЕ: old")


def test_correction_is_anchor_only_no_chronology() -> None:
    # Design §3.1: memory has the chronology — the correction prompt carries
    # ONLY the request + the current-text anchor (resume-failure fallback guard).
    p = _build_normalizer_prompt(
        event_context="ctx", existing_text=None, raw_text="убери дозу",
        last_normalized="Дюфастон 10 мг",
    )
    assert p == "Менеджер просит: убери дозу\nТЕКУЩИЙ ТЕКСТ (правим его): Дюфастон 10 мг"
    assert "ИСТОРИЯ ПРАВОК" not in p
```

  Add to `test_text_input_cli.py` (follow the file's existing fixture style — it drives `_normalization_task` / `start_cli_normalization` with AsyncMock bot/state; mirror the arrangement of the existing error-branch test):

```python
def test_recoverable_banner_keyboard_has_edit_and_cancel() -> None:
    from potential.flows.text_input_cli import _banner_keyboard

    kb = _banner_keyboard("timeout").inline_keyboard
    texts = [b.text for row in kb for b in row]
    assert FlowPrompts.edit_label() in texts
    assert FlowPrompts.flow_cancel_label() in texts


def test_fatal_banner_keyboard_cancel_only() -> None:
    from potential.flows.text_input_cli import _banner_keyboard

    for category in ("credit_limit", "auth"):
        kb = _banner_keyboard(category).inline_keyboard
        texts = [b.text for row in kb for b in row]
        assert texts == [FlowPrompts.flow_cancel_label()]


def test_unknown_and_unexpected_are_recoverable() -> None:
    from potential.flows.text_input_cli import _banner_keyboard

    for category in ("unknown", None, "server_overloaded", "rate_limit"):
        kb = _banner_keyboard(category).inline_keyboard
        texts = [b.text for row in kb for b in row]
        assert FlowPrompts.edit_label() in texts


async def test_clarification_lands_in_waiting_llm_review_with_edit_cancel() -> None:
    # Design §2.6: the ❓ screen is buttons-only — waiting_llm_review (typed text
    # blocked by the review content-rule), keyboard [✏️ Исправить][◀ Отмена].
    # Arrange exactly like the existing clarification test in this file, then:
    ...
    state.set_state.assert_awaited_with(
        current.replace("waiting_normalizing", "waiting_llm_review")
    )
    kb = sent_markup.inline_keyboard
    texts = [b.text for row in kb for b in row]
    assert FlowPrompts.edit_label() in texts and FlowPrompts.flow_cancel_label() in texts


async def test_entry_catch_all_triggers_on_no_last_normalized() -> None:
    # Trigger switched from `if not history:` to `if not last_normalized:`
    # (design §3.1) — fresh entry cleans slate; correction entry must NOT.
    ...  # drive start_cli_normalization twice using the file's existing fixtures:
         # data without last_normalized_text → leave_claude_surface called;
         # data with last_normalized_text="x" → NOT called.


async def test_translate_turn_runs_memoryless() -> None:
    # handle_confirm_callback's translate run_once passes remember=False
    # (design edge 7/12: self-contained one-shot, no transcripts, no resume).
    ...  # patch run_once in the module, assert kwargs["remember"] is False


async def test_confirm_clears_memory_after_translation() -> None:
    ...  # successful confirm path → process_manager.clear_memory awaited with tid
```

  Lifecycle drift-lock — extend the Task-3 rewrite with the uniform-✏️ source-lock:

```python
def test_clarification_branch_uses_review_state_not_input() -> None:
    # Design §2.6 (uniform ✏️ rule): typing reaches the model ONLY from
    # waiting_input — the ❓ branch must not transition there directly.
    assert '"waiting_input" if is_clarification' not in _CLI_SRC
```

  Kill-middleware test (extend its existing unit test file — `grep -rn "NormalizerKillMiddleware" tests/`):

```python
async def test_cancel_clears_memory_for_every_manager() -> None:
    ...  # existing arrangement; additionally assert each resolved manager got
         # clear_memory awaited with the tid (design §2.3 cancel boundary)
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/potential/flows/ tests/potential/middleware/ -x -q`
Expected: FAIL on every new test.

- [ ] **Step 3: Implement in `potential/flows/text_input_cli.py`:**
  - Delete: `_MAX_HISTORY_STEPS`, `_MAX_HISTORY_CHARS`, `_trim_history`, the `trim_oldest` import, the `history` parameter threading (`start_cli_normalization` → `_normalization_task` → `_normalization_task_body`), the `normalizer_history` FSM reads/writes, the «ИСТОРИЯ ПРАВОК» branch.
  - `_build_normalizer_prompt` becomes:

```python
def _build_normalizer_prompt(
    *,
    event_context: str,
    existing_text: str | None,
    raw_text: str,
    last_normalized: str,
) -> str:
    """First input → plain context / treatment-supplement body. Corrections →
    request + «ТЕКУЩИЙ ТЕКСТ (правим его)» anchor ONLY (design §2.1): the SDK
    session memory carries the chronology; the anchor stays as the one guard on
    the resume-failure fallback path."""
    if not last_normalized:
        if existing_text:
            return (
                f"ДЕЙСТВИЕ: дополнение лечения\n"
                f"ТЕКУЩЕЕ ЛЕЧЕНИЕ: {existing_text}\n"
                f"НОВЫЙ ВВОД: {raw_text}"
            )
        return f"КОНТЕКСТ: {event_context}\nВВОД: {raw_text}"
    return (
        f"Менеджер просит: {raw_text}\n"
        f"ТЕКУЩИЙ ТЕКСТ (правим его): {last_normalized}"
    )
```

  - Entry catch-all in `start_cli_normalization`: `if not history:` → `if not last_normalized:` (the `after` callback drops `normalizer_history=[]` from its update — keys: `last_normalized_text=""`, `correction_count=0`).
  - `OUTPUT-LANGUAGE:` wrap unchanged.
  - Banner keyboard helper (module level, after `_translate_prompt`):

```python
# Categories where retry-in-place makes sense (design §2.4); fatal categories
# (credit_limit, auth) get Cancel only. `None` = unclassified crash → recoverable.
_FATAL_CATEGORIES: frozenset[str] = frozenset({"credit_limit", "auth"})


def _banner_keyboard(category: str | None) -> InlineKeyboardMarkup:
    cancel_btn = styled_button(
        FlowPrompts.flow_cancel_label(),
        FlowStepCb(step=FlowStepAction.CANCEL).pack(),
        style="primary",
    )
    if category in _FATAL_CATEGORIES:
        return InlineKeyboardMarkup(inline_keyboard=[[cancel_btn]])
    edit_btn = styled_button(
        FlowPrompts.edit_label(),
        FlowStepCb(step=FlowStepAction.EDIT).pack(),
        style="primary",
    )
    return InlineKeyboardMarkup(inline_keyboard=[[edit_btn, cancel_btn]])
```

  - Use it at ALL FOUR banner/keyboard sites (replacing each hand-built `InlineKeyboardMarkup(inline_keyboard=[[cancel_btn]])`):
    1. `_normalization_task` except-branch → `_banner_keyboard(None)`.
    2. `_normalization_task_body` error branch → `_banner_keyboard(classified.category)`.
    3. `handle_confirm_callback` translation-error branch → `_banner_keyboard(classified.category)` (works via the restored `pre_confirm_state` = the flow's `waiting_llm_review` — design edge 13).
    4. The ❓ clarification card → `_banner_keyboard(None)` (✏️ + ◀ row).
  - ❓ state change in `_normalization_task_body`: `target = "waiting_llm_review"` unconditionally (delete the `"waiting_input" if is_clarification else ...` conditional); update the Bug-8 comment to say the ❓ answer now goes through ✏️ → `waiting_input` (uniform rule, design §2.6).
  - Translate turn: `run_once(bot, tid, process_manager, _translate_prompt(lang, last_text), remember=False)`.
  - Confirm boundary (design §2.3): after the successful-translation branch (right before building `CliSaveContext`), add `await process_manager.clear_memory(tid)`.
  - History append at the end of `_normalization_task_body`: keep `last_normalized_text=normalized` (+ `cli_msg_ids`), drop `normalizer_history`.
  - Module docstring: replace the "Continuity across corrections comes from the FSM-stored chronology" sentence with "Continuity across corrections is the SDK session's own memory (Redis transcript + resume); the «ТЕКУЩИЙ ТЕКСТ» anchor remains as the resume-fallback guard."

  **In `potential/middleware/normalizer_kill.py`** — inside the cancel branch, after `manager.stop_background(...)`:

```python
                for manager_type in self._manager_types:
                    manager = await container.get(manager_type)
                    manager.stop_background(tid, reason="cancel")
                    await manager.clear_memory(tid)
```

   (One loop; memory boundary «`[◀ Отмена]` at any point» — design §2.3.)

- [ ] **Step 4: Run**

Run: `pytest tests/potential/ -v`
Expected: PASS, including: content-filter drift-lock still 60 (no SG/state changes — verify `pytest tests/libs/middleware/test_content_filter_drift.py -q`), cancel-StateFilter drift-lock untouched, `test_card_no_fsm_read` untouched.

- [ ] **Step 5: Commit**

```bash
git add potential/ tests/potential/
git commit -m "feat(potential): normalizer onto SDK memory — banner [✏️][◀], ❓ buttons-only screen, memoryless translate (design 2.4/2.6, 3.1)"
```

---

### Task 9: Delete the orphaned trimmer

**Files:** Delete `libs/common/trim.py`, `tests/libs/common/test_trim.py`.

- [ ] **Step 1: Re-grep (MANDATORY before deleting)**

```bash
grep -rn "trim_oldest" --include="*.py" . | grep -v ".venv"
```
Expected: only `libs/common/trim.py` + `tests/libs/common/test_trim.py`. If any other hit appears — STOP, investigate.

- [ ] **Step 2: Delete + run**

```bash
git rm libs/common/trim.py tests/libs/common/test_trim.py
pytest tests/libs/ -x -q
```
Expected: PASS.

- [ ] **Step 3: Commit**

```bash
git commit -m "refactor(libs): delete trim_oldest — both history trimmers are gone (design 3.1)"
```

---

### Task 10: Deploy — bundled CLI + RAM knobs

**Files:** Modify `deployment/Dockerfile`, `deployment/compose.yaml`.

- [ ] **Step 1: Dockerfile** — delete the whole Node block (currently lines 54-58):

```dockerfile
# DELETE THESE LINES:
# Node.js 22 + Claude CLI (required by qa-assistant)
RUN curl -fsSL https://deb.nodesource.com/setup_22.x | bash - && \
    apt-get install -y --no-install-recommends nodejs && \
    npm install -g @anthropic-ai/claude-code && \
    rm -rf /var/lib/apt/lists/*
```

  Replace with a comment so nobody re-adds it:

```dockerfile
# Claude CLI: the engine uses the SDK-bundled self-contained binary in
# site-packages (claude_agent_sdk/_bundled/claude) — version pinned via uv.lock,
# read-only-container compatible. NO system npm CLI (it drifted: 2.1.156 vs
# bundled 2.1.170) and NO Node runtime needed.
```

  Keep `curl` in the apt list (used by other steps? verify: `grep -n curl deployment/Dockerfile` — it was needed only for nodesource; if no other use, remove `curl` too, leanest image; `git` etc. stay).

- [ ] **Step 2: compose.yaml** — api service memory limit `1024M` → `2048M` (design §11: 488 MiB baseline + 2 × ~400 MB CLI under Semaphore(2) needs headroom; host has ~2.8 GB available):

```yaml
    deploy:
      resources:
        limits:
          memory: 2048M
        reservations:
          memory: 128M
```

- [ ] **Step 3: Build check**

```bash
docker build -f deployment/Dockerfile -t bots-sdk-check . 2>&1 | tail -5
```
Expected: successful build (or at minimum a clean parse past the deleted block if a full local build is impractical — then verify at the deploy gate).

- [ ] **Step 4: Commit**

```bash
git add deployment/Dockerfile deployment/compose.yaml
git commit -m "deploy: SDK-bundled Claude CLI (drop npm install + Node), api memory 2GiB (design 11)"
```

**Deploy-day manual steps (NOT code — record in handoff):** (1) deploy the pre-existing ~45-commit master→main backlog BEFORE this phase ships (own gate); (2) at THIS phase's deploy: `rm -rf /app/.claude/projects` once on prod + add `"cleanupPeriodDays": 7` to the claude-auth volume's `settings.json` (NEVER 0 — #23710); (3) 2026-06-16 owner checks the Usage "Agent SDK" line.

---

### Task 11: Logging registry

**Files:** Modify `docs/logging-events.md`, `docs/potential/system/logging-events.md`.

- [ ] **Step 1: Add the new events to both registries** (match each file's existing table format):
  - `claude_session_resumed` — folded into `claude_process_started` (`resumed`/`sid` fields) — document the fields.
  - `claude_session_resume_failed` (warning) — resume fallback, the ONE non-error Claude event.
  - `claude_session_cleared` (info) — boundary tag: surface/tid/sid.
  - `claude_transcript_appended` (debug) / `claude_transcript_loaded` (info).
  - `claude_mirror_append_failed` (warning) — Redis mirror hole.
  - Note the change: every `classify_error` consumer now logs at `error` (severity routing removed).

- [ ] **Step 2: Commit**

```bash
git add docs/logging-events.md docs/potential/system/logging-events.md
git commit -m "docs(logging): claude-sdk-memory events registered"
```

---

### Task 12 (FINAL): Spec-pair sync — 100 % match with shipped code

**Files (design §8 table — all SEVEN):**
- `docs/qa/assistant.md` (MANAGER → Skill)
- `docs/qa/system/assistant-claude.md` (SYSTEM)
- `docs/qa/system/claude-code-errors-and-compaction.md` (SYSTEM)
- `docs/potential/llm-normalization.md` (MANAGER → Skill)
- `docs/potential/system/llm-normalization.md` (SYSTEM)
- `docs/potential/system/normalizer/potential-normalizer-claude.md` (SYSTEM)
- (logging registries already done in Task 11)

- [ ] **Step 1: Grep the rendering code FIRST** (RU/UZ table source — NEVER invent):

```bash
grep -n "_t(ru=" libs/templates/waiting_phrases.py libs/templates/claude_banners.py libs/templates/flows.py potential/flows/normalizer_templates.py qa/features/qa_assistant/templates.py
```

- [ ] **Step 2: MANAGER specs** (English prose + English mock-ups; every RU/UZ string ONLY in the per-skill `## Все строки (RU / UZ)` table, UZ verbatim from Step 1's grep; ≤500 lines each; frontmatter `description` present):
  - `docs/qa/assistant.md`: two-phase animation (⏳ Starting → thinking phrases, walking dots every 1.5 s); memory = full within a visit (the assistant remembers the whole conversation INCLUDING what it looked up), cleared on tab-leave and on `/start`; on failure a ⚠️ banner replaces the answer — just re-ask; a resume hiccup is invisible (worst case the assistant forgets the visit's earlier turns but always answers). RU/UZ table: + `⏳ Запускаюсь / ⏳ Ishga tushyapman`.
  - `docs/potential/llm-normalization.md`: ❓ clarification screen is buttons-only — `[✏️ Edit] [◀ Cancel]`; typing on it shows the «use the menu buttons» notice; ✏️ then type the answer. Error banners: recoverable show `[✏️ Edit][◀ Cancel]` (retry in place, everything already agreed survives), fatal (limit/access) show `[◀ Cancel]` only. Two-phase animation + dots. The model remembers ALL corrections of the current note (and the ❓ exchange) until ✅ Confirm / ◀ Cancel / a new note. THE rule stated once: typing reaches the model only after the bot asks for text. RU/UZ tables refreshed from code (launch phrase + banner labels are existing `_t` pairs — copy verbatim).

- [ ] **Step 3: SYSTEM specs:**
  - `docs/qa/system/assistant-claude.md`: continuity = native SDK session memory (no history-in-prompt preamble).
  - `docs/qa/system/claude-code-errors-and-compaction.md`: engine = Agent SDK `query()` + `session_store`/`resume` (pointer `claude:sid:{surface}:{tid}`, transcript `claude:tr:{surface}:{sid}:{subpath|-}`, TTL 7 d, re-capture-overwrite, ONE fresh retry on resume failure); all errors → error topic (severity split deleted); two-phase animation; drop the history-feeding description written on 2026-06-10.
  - `docs/potential/system/llm-normalization.md`: §4 memory-model table (transcript/pointer/FSM), deletion-boundary table (incl. kill-middleware + confirm `clear_memory`), banner keyboards per category, ❓ → `waiting_llm_review`, translate turn memory-less, `Semaphore(2)`.
  - `docs/potential/system/normalizer/potential-normalizer-claude.md`: one line — the dialog history is the session's own turns now; the «ТЕКУЩИЙ ТЕКСТ» anchor remains the editing contract.

- [ ] **Step 4: Verify the docs drift-lock + skills regeneration source**

```bash
pytest tests/libs/docs/ -q          # Cyrillic-outside-tables lock must be green
bash setup_qa_assistant.sh 2>/dev/null || true   # if runnable locally — regen skills
```

- [ ] **Step 5: Full gate**

```bash
pytest tests/call_bot/ tests/libs/ tests/potential/ tests/qa/
```
Expected: ALL PASS.

- [ ] **Step 6: Commit**

```bash
git add docs/
git commit -m "docs(specs): claude-sdk-memory spec pairs synced 100% to shipped code (design §8)"
```

---

## Post-plan notes (for the handoff)

- `.claude/rules/templates.md` §14 still describes severity ROUTING — needs an OWNER-authorized edit after this ships (rules files are out of phase scope). Same for any severity mention in `.claude/rules/` — flag, never edit.
- Post-work runs in its own clean session: `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`.
- Deploy sequencing + manual deploy-day steps: see Task 10 box.
- Watch in post-work: the emitted-kinds drift-lock and both animation-safety tests are the regression tripwires for the engine/runner rewrite.
