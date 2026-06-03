# 100% Behavioural Capture (logging foundation) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (inline, this project forbids subagents in Execute) to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make every manager action reconstructable from logs alone, on all three surfaces (обзвон / потенциальные / помощник), with every line attributed to the manager (`manager_id` + pseudonym) AND the girl (`contact_id`) — guaranteed by ONE central capture middleware, not by 174 handlers.

**Architecture:** A new `BehaviourLogMiddleware` is the single source of raw capture. It sits LAST in `get_global_middleware()` (on `dp.update.outer_middleware`, above `ThrottleMiddleware`). On entry it binds `contact_id` from the currently-open card via an injected resolver, so every downstream business event is attributable. After the handler runs (POST-phase) it emits `button_pressed` / `message_received` / `popup_shown` at INFO — emitted in POST so `manager_id` (bound by `ManagerAccessMiddleware`) and `contact_id` are already in contextvars. `LoggingContextMiddleware` adds a per-update `flow_run_id`. Webhook call handlers bind `manager_id` from the Unitalk meta.

**Tech Stack:** Python 3.13, aiogram 3.27 middleware, structlog 25.x contextvars, Dishka DI, asyncio Redis (existing session repos), pytest-asyncio.

---

## Read before executing — Audit trail

Skills READ in main context (with why):
- **structured-logging** — the whole feature: contextvars binding scope, event naming, PII-in-logs exception (names/phones ARE logged here per logging.md §2), `capture_logs(processors=[merge_contextvars])` testing gotcha, `cache_logger_on_first_use` gotcha.
- **async-python-patterns** — middleware is async; the resolver does an awaited Redis read on the hot inbound path; `CancelledError` is `BaseException` (don't swallow); narrow-except discipline for the capture side-channel.
- **telegram-features** — aiogram middleware ordering (outer-update vs inner-callback), `Update.event` unwrap, `CallbackData.__prefix__`, `CallbackAnswer` injected under `data["callback_answer"]`, `CallbackAnswerMiddleware(pre=True)`.
- **python-testing-strategies** — unit vs integration boundaries, `AsyncMock(spec=...)`, capture_logs, one-concept-per-test.
- **python-layered-architecture** — monorepo boundary: `libs/` MUST NOT import `call_bot`/`potential`; the contact resolver is therefore built in the composition root (`main.py`) and injected, keeping the middleware generic.
- **error-handling-patterns** — the resolver's Redis read is wrapped in a narrow `except (RedisError, OSError)` so a capture failure never breaks the user's flow (no silent bot failure: it logs a WARNING but the handler still runs).

Skills SKIPPED (with proof):
- **python-design-patterns** — no hierarchy; one middleware + a Strategy-style injected `Callable`. No God class.
- **python-performance** — only adds 1–2 Redis `HGET`s per inbound update (documented cost, well under the 500 ms budget); no algorithm/data-structure change.
- **postgres-patterns / db-audit** — AC #9: zero migrations, zero SQL. Nothing touches the DB schema.
- **redis-patterns** — reuses existing `RedisTraineeSession` / `RedisPotentialSession` read methods; no new keys, structures, or pooling.
- **python-idioms** — standard idioms only; no special-syntax surface.
- **fastapi-patterns** — webhook handlers get a 2-line contextvar bind; no new routes, schemas, or deps.
- **docker-patterns / docker-networking-images** — no container/compose change (journald 10 GB done in Part B).
- **test-quality** — that's a post-work command; covered there.

## Design refinements decided during planning (READ THIS FIRST)

Two anchors in the design needed a concrete realization that the codebase forced. Both preserve the design's INTENT and acceptance criteria; they are flagged here for auditability.

1. **Contact-id surface = `active_tab`, not callback-prefix.** The design said "callbacks → by callback_data prefix; messages → by FSM group; ambiguous → read both, bind if exactly one." Reality: after a trainee uses BOTH tabs, *both* sessions hold a stale opened-id, so "read both, bind if one" binds *neither* (the common case → contact_id usually empty). `RedisTraineeSession.active_tab` is documented as "the single source of truth for what the trainee currently sees", and the bot keeps ONE editable main message per tab (no cross-tab stale buttons). So we resolve by `active_tab`: `obzvon` → `current_contact_id`, `potential` → `opened_contact_id`, else none. This is correct in every real case, simpler, and keeps `libs/` free of feature callback-prefix knowledge (no `*/callbacks.py` coupling, no prefix drift-lock).

2. **Resolver built from `storage.redis` in `create_dp`, NOT the Dishka container.** The design anchor #4 says "add `BehaviourLogMiddleware` last in `get_global_middleware()`". Those middlewares are registered in `create_dp` (`main.py:91`), BEFORE Dishka's `ContainerMiddleware` (registered in the lifespan at `main.py:190` via `setup_dishka(... observer.outer_middleware(...))`). So `BehaviourLogMiddleware` is OUTER to Dishka → `data[CONTAINER_NAME]` is absent on entry and the request sub-container is already CLOSED in POST. It therefore cannot resolve REQUEST-scope session repos. Resolution: `aiogram.RedisStorage` exposes its client as `storage.redis`; `create_dp` builds the two stateless session wrappers from it and passes a ready resolver into `get_global_middleware(resolve_open_contact=...)`. This keeps the middleware inside `get_global_middleware()` exactly as the §13 drift-lock requires, with zero container dependency. Tests calling `create_dp(MemoryStorage())` (which has no `.redis`) get `resolver=None` → no contact binding (safe).

3. **`docs/logging-events.md` (one shared registry)** instead of three near-identical `docs/{call,potential,qa}/logging-events.md` stubs — the captured events are CENTRAL (emitted once for every surface), so a single registry is the honest source. (logging.md §8 asks for a registry; this satisfies it.)

## File Structure

| File | Responsibility |
|---|---|
| `libs/middleware/dispatcher/behaviour_log.py` | NEW — the central capture middleware + `ContactResolver` type alias. Generic: no feature imports. |
| `libs/middleware/dispatcher/logging_context.py` | + `flow_run_id` (uuid4) in the per-update bind. |
| `libs/middleware/feature/manager_access.py` | + bind `manager_id` + `manager` (pseudonym) on grant. |
| `libs/middleware/__init__.py` | `get_global_middleware(resolve_open_contact=None)` appends `BehaviourLogMiddleware` last; export it. |
| `main.py` | `create_dp` builds the `active_tab` resolver from `storage.redis` and passes it in. |
| `call_bot/api/routes/call_end.py`, `call_answer.py` | bind `manager_id` + `contact_id` from meta. |
| `docs/logging-events.md` | NEW — shared registry of the central events + context keys. |
| `tests/libs/middleware/test_behaviour_log.py` | NEW — unit tests for the middleware. |
| `tests/libs/logging/test_behaviour_capture.py` | NEW — drift-lock (wiring + manager bind + flow_run_id). |
| `tests/libs/middleware/test_logging_context.py` | + flow_run_id test. |
| `tests/libs/middleware/test_manager_access.py` | + attribution-bind test. |
| `tests/libs/middleware/test_middleware_discovery.py` | UPDATE — now 4 middlewares, BehaviourLog last. |
| `tests/libs/middleware/test_content_filter_chain_order.py` | UPDATE — chain now ends with BehaviourLogMiddleware. |
| `tests/call_bot/api/test_webhook_attribution.py` | NEW — webhook manager_id/contact_id bind. |

## Test scope per the project

Run targeted: `pytest tests/call_bot/ tests/libs/ tests/potential/` (~15 s). Final task runs it whole.

---

### Task 1: `flow_run_id` in `LoggingContextMiddleware`

**Files:**
- Modify: `libs/middleware/dispatcher/logging_context.py`
- Test: `tests/libs/middleware/test_logging_context.py`

- [ ] **Step 1: Write the failing test**

Add to `tests/libs/middleware/test_logging_context.py`, inside `class TestLoggingContextMiddleware`:

```python
    async def test_binds_flow_run_id(
        self,
        middleware: LoggingContextMiddleware,
    ) -> None:
        """A per-update flow_run_id (uuid4 string) is bound while the handler runs."""
        captured: dict[str, object] = {}

        async def capturing_handler(event: object, data: dict[str, object]) -> None:
            captured.update(structlog.contextvars.get_contextvars())

        user = AsyncMock()
        user.id = 7
        event = AsyncMock(spec=Update)
        event.event_type = "message"
        data: dict[str, object] = {"event_from_user": user}

        await middleware(capturing_handler, event, data)

        flow_run_id = captured["flow_run_id"]
        assert isinstance(flow_run_id, str)
        assert len(flow_run_id) == 36  # uuid4 canonical form

    async def test_flow_run_id_differs_per_update(
        self,
        middleware: LoggingContextMiddleware,
    ) -> None:
        ids: list[str] = []

        async def capturing_handler(event: object, data: dict[str, object]) -> None:
            ids.append(structlog.contextvars.get_contextvars()["flow_run_id"])

        user = AsyncMock()
        user.id = 7
        event = AsyncMock(spec=Update)
        event.event_type = "message"

        await middleware(capturing_handler, event, {"event_from_user": user})
        await middleware(capturing_handler, event, {"event_from_user": user})

        assert ids[0] != ids[1]
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/libs/middleware/test_logging_context.py -v`
Expected: `test_binds_flow_run_id` FAILS with `KeyError: 'flow_run_id'`.

- [ ] **Step 3: Implement**

Edit `libs/middleware/dispatcher/logging_context.py`. Add the import and the bind:

```python
"""Logging context middleware — binds user_id, update_type, flow_run_id."""

from collections.abc import Awaitable, Callable
from typing import Any
from uuid import uuid4

import structlog
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Update

logger = structlog.get_logger(__name__)


class LoggingContextMiddleware(BaseMiddleware):
    """Bind user_id, update_type and a per-update flow_run_id on every update."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        structlog.contextvars.clear_contextvars()

        user = data.get("event_from_user")
        user_id: int | None = user.id if user else None
        update_type: str = "unknown"
        if isinstance(event, Update):
            update_type = event.event_type

        structlog.contextvars.bind_contextvars(
            user_id=user_id,
            update_type=update_type,
            flow_run_id=str(uuid4()),
        )
        try:
            return await handler(event, data)
        finally:
            structlog.contextvars.clear_contextvars()
```

- [ ] **Step 4: Run to verify it passes**

Run: `pytest tests/libs/middleware/test_logging_context.py -v`
Expected: PASS (including the existing clear-after / clear-on-error tests — `clear_contextvars()` removes `flow_run_id` too).

- [ ] **Step 5: Commit**

```bash
git add libs/middleware/dispatcher/logging_context.py tests/libs/middleware/test_logging_context.py
git commit -m "feat(logging): bind per-update flow_run_id in LoggingContextMiddleware"
```

---

### Task 2: `ManagerAccessMiddleware` binds `manager_id` + `manager`

**Files:**
- Modify: `libs/middleware/feature/manager_access.py:112`
- Test: `tests/libs/middleware/test_manager_access.py`

- [ ] **Step 1: Write the failing test**

Add `import structlog` to the top of `tests/libs/middleware/test_manager_access.py`, then add inside `class TestManagerAccessMiddleware`:

```python
    async def test_grant_binds_manager_attribution(
        self,
        reader: AsyncMock,
    ) -> None:
        """On grant, manager_id (telegram_id) + manager (pseudonym) hit contextvars."""
        structlog.contextvars.clear_contextvars()
        reader.get_by_telegram_id.return_value = _make_manager()  # pseudonym="Test"
        mw = _make_mw()
        msg = _make_message(MANAGER_TG_ID)
        captured: dict[str, object] = {}

        async def capturing_handler(event: object, data: dict[str, object]) -> str:
            captured.update(structlog.contextvars.get_contextvars())
            return "ok"

        await mw(capturing_handler, msg, _make_data(reader))

        assert captured["manager_id"] == MANAGER_TG_ID
        assert captured["manager"] == "Test"
        structlog.contextvars.clear_contextvars()
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/libs/middleware/test_manager_access.py::TestManagerAccessMiddleware::test_grant_binds_manager_attribution -v`
Expected: FAIL with `KeyError: 'manager_id'`.

- [ ] **Step 3: Implement**

In `libs/middleware/feature/manager_access.py`, in `_check_access`, replace the grant block (currently lines 112–113):

```python
        data[self._data_key] = manager
        return True
```

with:

```python
        data[self._data_key] = manager
        # 100% behavioural capture: every downstream event of this update is
        # attributable to the manager. The lookup already happened above — no
        # extra DB call. Cleared by LoggingContextMiddleware's clear_contextvars.
        structlog.contextvars.bind_contextvars(
            manager_id=user_id,
            manager=manager.pseudonym,
        )
        return True
```

(`structlog` is already imported in this file.)

- [ ] **Step 4: Run to verify it passes**

Run: `pytest tests/libs/middleware/test_manager_access.py -v`
Expected: PASS (all existing tests + the new one).

- [ ] **Step 5: Commit**

```bash
git add libs/middleware/feature/manager_access.py tests/libs/middleware/test_manager_access.py
git commit -m "feat(logging): bind manager_id+manager on access grant for attribution"
```

---

### Task 3: `BehaviourLogMiddleware` (the central capture)

**Files:**
- Create: `libs/middleware/dispatcher/behaviour_log.py`
- Test: `tests/libs/middleware/test_behaviour_log.py`

- [ ] **Step 1: Write the failing test**

Create `tests/libs/middleware/test_behaviour_log.py`:

```python
"""Tests for BehaviourLogMiddleware — the single source of raw behavioural capture."""

from unittest.mock import AsyncMock, MagicMock

import pytest
import structlog
from aiogram.types import CallbackQuery, Message
from aiogram.utils.callback_answer import CallbackAnswer
from redis.exceptions import RedisError
from structlog.contextvars import merge_contextvars
from structlog.testing import capture_logs

from libs.middleware.dispatcher.behaviour_log import BehaviourLogMiddleware


@pytest.fixture(autouse=True)
def _clean_ctx() -> None:
    structlog.contextvars.clear_contextvars()


def _callback(data: str = "trainee:call:1", user_id: int = 7) -> MagicMock:
    cb = MagicMock(spec=CallbackQuery)
    cb.data = data
    return cb


def _message(text: str | None = "hello", user_id: int = 7) -> MagicMock:
    msg = MagicMock(spec=Message)
    msg.text = text
    msg.caption = None
    msg.content_type = "text"
    return msg


def _data(user_id: int = 7, **extra: object) -> dict[str, object]:
    user = MagicMock()
    user.id = user_id
    return {"event_from_user": user, **extra}


class TestBehaviourLogMiddleware:
    async def test_button_pressed_emitted_in_post(self) -> None:
        mw = BehaviourLogMiddleware()
        handler = AsyncMock(return_value="ok")

        with capture_logs() as logs:
            result = await mw(handler, _callback("trainee:call:1"), _data())

        assert result == "ok"
        events = [e for e in logs if e["event"] == "button_pressed"]
        assert len(events) == 1
        assert events[0]["callback_data"] == "trainee:call:1"
        assert isinstance(events[0]["seq"], int)

    async def test_message_received_emitted(self) -> None:
        mw = BehaviourLogMiddleware()

        with capture_logs() as logs:
            await mw(AsyncMock(), _message("hi there"), _data())

        events = [e for e in logs if e["event"] == "message_received"]
        assert len(events) == 1
        assert events[0]["text"] == "hi there"
        assert events[0]["content_type"] == "text"

    async def test_popup_shown_when_callback_answer_has_text(self) -> None:
        mw = BehaviourLogMiddleware()
        answer = MagicMock(spec=CallbackAnswer)
        answer.text = "Звонок инициирован"

        with capture_logs() as logs:
            await mw(AsyncMock(), _callback(), _data(callback_answer=answer))

        events = [e for e in logs if e["event"] == "popup_shown"]
        assert len(events) == 1
        assert events[0]["text"] == "Звонок инициирован"

    async def test_no_popup_when_text_empty(self) -> None:
        mw = BehaviourLogMiddleware()
        answer = MagicMock(spec=CallbackAnswer)
        answer.text = None

        with capture_logs() as logs:
            await mw(AsyncMock(), _callback(), _data(callback_answer=answer))

        assert not [e for e in logs if e["event"] == "popup_shown"]

    async def test_contact_id_bound_from_resolver_for_downstream(self) -> None:
        """Resolver runs on ENTRY so business events emitted during the handler
        also carry contact_id."""
        resolver = AsyncMock(return_value=42)
        mw = BehaviourLogMiddleware(resolver)
        seen: dict[str, object] = {}

        async def handler(event: object, data: dict[str, object]) -> None:
            seen.update(structlog.contextvars.get_contextvars())

        await mw(handler, _callback(), _data(user_id=7))

        resolver.assert_awaited_once_with(7)
        assert seen["contact_id"] == 42

    async def test_contact_id_on_button_pressed(self) -> None:
        resolver = AsyncMock(return_value=42)
        mw = BehaviourLogMiddleware(resolver)

        with capture_logs(processors=[merge_contextvars]) as logs:
            await mw(AsyncMock(), _callback(), _data())

        event = next(e for e in logs if e["event"] == "button_pressed")
        assert event["contact_id"] == 42

    async def test_manager_id_lands_on_button_pressed(self) -> None:
        """POST-phase emit picks up manager_id bound DURING the handler."""
        resolver = AsyncMock(return_value=42)
        mw = BehaviourLogMiddleware(resolver)

        async def handler(event: object, data: dict[str, object]) -> None:
            structlog.contextvars.bind_contextvars(manager_id=99, manager="alpha")

        with capture_logs(processors=[merge_contextvars]) as logs:
            await mw(handler, _callback(), _data())

        event = next(e for e in logs if e["event"] == "button_pressed")
        assert event["manager_id"] == 99
        assert event["manager"] == "alpha"
        assert event["contact_id"] == 42

    async def test_no_resolver_binds_no_contact(self) -> None:
        mw = BehaviourLogMiddleware(None)
        seen: dict[str, object] = {}

        async def handler(event: object, data: dict[str, object]) -> None:
            seen.update(structlog.contextvars.get_contextvars())

        await mw(handler, _callback(), _data())

        assert "contact_id" not in seen

    async def test_resolver_error_is_swallowed(self) -> None:
        """A capture-side Redis failure must NOT break the user's flow."""
        resolver = AsyncMock(side_effect=RedisError("down"))
        mw = BehaviourLogMiddleware(resolver)
        handler = AsyncMock(return_value="ok")

        with capture_logs() as logs:
            result = await mw(handler, _callback(), _data())

        assert result == "ok"
        handler.assert_awaited_once()
        assert any(e["event"] == "contact_id_resolve_failed" for e in logs)
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/libs/middleware/test_behaviour_log.py -v`
Expected: collection error / `ModuleNotFoundError: libs.middleware.dispatcher.behaviour_log`.

- [ ] **Step 3: Implement**

Create `libs/middleware/dispatcher/behaviour_log.py`:

```python
"""BehaviourLogMiddleware — the single source of 100% behavioural capture.

Registered LAST in `get_global_middleware()` (on `dp.update.outer_middleware`,
ABOVE `ThrottleMiddleware`), so even throttled/spam clicks are captured.

Two-phase by design:
  ENTRY — resolve the currently-open contact (via an injected resolver) and bind
          `contact_id`, so EVERY downstream business event of this update is
          attributed to the girl.
  POST  — emit the raw inbound fact (`button_pressed` / `message_received`) and
          the outbound popup (`popup_shown`) AFTER the handler, when `manager_id`
          (bound by `ManagerAccessMiddleware`) and `contact_id` are in contextvars.

Handlers emit ONLY business events and NEVER raw-log buttons/messages — 100%
reconstruction relies on this central layer, not per-handler discipline.

The middleware is generic: it imports no feature code. The resolver (which knows
about `call_bot`/`potential` sessions) is built and injected by the composition
root (`main.py`), honouring the libs→features boundary.
"""

from __future__ import annotations

import itertools
from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject, Update
from aiogram.utils.callback_answer import CallbackAnswer
from redis.exceptions import RedisError

logger = structlog.get_logger(__name__)

type ContactResolver = Callable[[int], Awaitable[int | None]]

# In-process monotonic sequence: gives a total order across captured events even
# when timestamps collide. Resets on restart (acceptable — flow_run_id + ts pin
# absolute time; seq pins intra-second order).
_seq = itertools.count(1)


class BehaviourLogMiddleware(BaseMiddleware):
    """Central raw capture: button_pressed / message_received / popup_shown."""

    __slots__ = ("_resolve_contact",)

    def __init__(self, resolve_open_contact: ContactResolver | None = None) -> None:
        self._resolve_contact = resolve_open_contact

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        user_id: int | None = user.id if user else None

        if user_id is not None and self._resolve_contact is not None:
            await self._bind_contact_id(user_id)

        result = await handler(event, data)

        # POST-phase: manager_id is now bound (if the actor is a manager) and
        # contact_id was bound above — so the raw line is fully attributed.
        self._emit(event, data)
        return result

    async def _bind_contact_id(self, user_id: int) -> None:
        try:
            contact_id = await self._resolve_contact(user_id)  # type: ignore[misc]
        except (RedisError, OSError):
            # Capture is a side-channel: a Redis blip must never break the flow.
            logger.warning("contact_id_resolve_failed", exc_info=True)
            return
        if contact_id is not None:
            structlog.contextvars.bind_contextvars(contact_id=contact_id)

    @staticmethod
    def _emit(event: TelegramObject, data: dict[str, Any]) -> None:
        inbound = event.event if isinstance(event, Update) else event
        if isinstance(inbound, CallbackQuery):
            logger.info("button_pressed", callback_data=inbound.data, seq=next(_seq))
            answer = data.get("callback_answer")
            if isinstance(answer, CallbackAnswer) and answer.text:
                logger.info("popup_shown", text=answer.text)
        elif isinstance(inbound, Message):
            logger.info(
                "message_received",
                text=inbound.text or inbound.caption,
                content_type=inbound.content_type,
                seq=next(_seq),
            )
```

- [ ] **Step 4: Run to verify it passes**

Run: `pytest tests/libs/middleware/test_behaviour_log.py -v`
Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/middleware/dispatcher/behaviour_log.py tests/libs/middleware/test_behaviour_log.py
git commit -m "feat(logging): add central BehaviourLogMiddleware (button/message/popup + contact_id)"
```

---

### Task 4: Wire `BehaviourLogMiddleware` into `get_global_middleware` + `create_dp` resolver

**Files:**
- Modify: `libs/middleware/__init__.py`
- Modify: `main.py` (`create_dp`, ~lines 74–92)
- Test: `tests/libs/middleware/test_middleware_discovery.py`, `tests/libs/middleware/test_content_filter_chain_order.py`

- [ ] **Step 1: Update the failing tests**

In `tests/libs/middleware/test_middleware_discovery.py`, change `test_returns_list` and add a position test:

```python
    def test_returns_list(self) -> None:
        mws = get_global_middleware()
        assert isinstance(mws, list)
        assert len(mws) == 4

    def test_behaviour_log_last(self) -> None:
        from libs.middleware.dispatcher.behaviour_log import BehaviourLogMiddleware

        mws = get_global_middleware()
        assert isinstance(mws[3], BehaviourLogMiddleware)
```

In `tests/libs/middleware/test_content_filter_chain_order.py`, extend the expected chain in `test_dp_update_outer_chain_unchanged`:

```python
    assert update_types == [
        "ErrorsMiddleware",
        "UserContextMiddleware",
        "FSMContextMiddleware",
        "TelegramErrorMiddleware",
        "LoggingContextMiddleware",
        "LangMiddleware",
        "BehaviourLogMiddleware",
    ], f"unexpected update outer-middleware chain: {update_types}"
```

- [ ] **Step 2: Run to verify they fail**

Run: `pytest tests/libs/middleware/test_middleware_discovery.py tests/libs/middleware/test_content_filter_chain_order.py -v`
Expected: `test_returns_list` FAILS (`3 != 4`), `test_behaviour_log_last` FAILS (import/index), chain-order FAILS (missing `BehaviourLogMiddleware`).

- [ ] **Step 3: Implement — `libs/middleware/__init__.py`**

```python
"""Shared middleware library."""

from aiogram import BaseMiddleware

from libs.middleware.dialog.content_filter import ContentFilterMiddleware, ContentRule
from libs.middleware.dispatcher.behaviour_log import (
    BehaviourLogMiddleware,
    ContactResolver,
)
from libs.middleware.dispatcher.error_handler import TelegramErrorMiddleware
from libs.middleware.dispatcher.lang import LangMiddleware
from libs.middleware.dispatcher.logging_context import LoggingContextMiddleware
from libs.middleware.dispatcher.throttle import ThrottleMiddleware

__all__ = [
    "BehaviourLogMiddleware",
    "ContactResolver",
    "ContentFilterMiddleware",
    "ContentRule",
    "LangMiddleware",
    "LoggingContextMiddleware",
    "TelegramErrorMiddleware",
    "ThrottleMiddleware",
    "get_global_middleware",
]


def get_global_middleware(
    resolve_open_contact: ContactResolver | None = None,
) -> list[BaseMiddleware]:
    """Global middleware in execution order (first = outermost).

    `BehaviourLogMiddleware` is LAST → on `dp.update.outer_middleware` above
    `ThrottleMiddleware`, capturing every (incl. spam) click. The resolver is
    injected by the composition root so `libs/` imports no feature code; when
    None (e.g. MemoryStorage tests) no contact_id is bound.
    """
    return [
        TelegramErrorMiddleware(),
        LoggingContextMiddleware(),
        LangMiddleware(),
        BehaviourLogMiddleware(resolve_open_contact),
    ]
```

- [ ] **Step 4: Implement — `main.py` `create_dp`**

Add a module-level helper above `create_dp` (after the imports / near the other helpers):

```python
def _build_open_contact_resolver(storage: BaseStorage):
    """Build the active-tab → open-contact resolver for BehaviourLogMiddleware.

    Returns None when the storage has no Redis client (e.g. MemoryStorage in
    unit tests) → no contact_id binding. Reads only existing session fields:
    obzvon `current_contact_id` / potential `opened_contact_id`, picked by the
    `active_tab` single-source-of-truth.
    """
    redis = getattr(storage, "redis", None)
    if redis is None:
        return None

    from call_bot.repositories.redis_session import RedisTraineeSession
    from potential.repositories.redis_potential_session import RedisPotentialSession

    trainee_session = RedisTraineeSession(redis)
    potential_session = RedisPotentialSession(redis)

    async def resolve(telegram_id: int) -> int | None:
        tab = await trainee_session.get_active_tab(telegram_id)
        if tab == "obzvon":
            return await trainee_session.get_current_contact_id(telegram_id)
        if tab == "potential":
            state = await potential_session.get_ui_state(telegram_id)
            return state["opened_contact_id"]
        return None

    return resolve
```

Then in `create_dp`, replace the middleware-attach loop (currently lines 91–92):

```python
    for mw in get_global_middleware():
        dp.update.outer_middleware(mw)
```

with:

```python
    resolve_open_contact = _build_open_contact_resolver(storage)
    for mw in get_global_middleware(resolve_open_contact=resolve_open_contact):
        dp.update.outer_middleware(mw)
```

Confirm `BaseStorage` is already imported in `main.py` (it is — `create_dp(storage: BaseStorage)`).

- [ ] **Step 5: Run to verify everything passes**

Run: `pytest tests/libs/middleware/ tests/call_bot/test_main.py -v`
Expected: PASS (the two updated tests + all existing middleware tests).

- [ ] **Step 6: Commit**

```bash
git add libs/middleware/__init__.py main.py tests/libs/middleware/test_middleware_discovery.py tests/libs/middleware/test_content_filter_chain_order.py
git commit -m "feat(logging): wire BehaviourLogMiddleware last + active_tab contact resolver"
```

---

### Task 5: Webhook call handlers bind `manager_id` + `contact_id`

**Files:**
- Modify: `call_bot/api/routes/call_end.py:91`
- Modify: `call_bot/api/routes/call_answer.py:32`
- Test: `tests/call_bot/api/test_webhook_attribution.py`

- [ ] **Step 1: Write the failing test**

Create `tests/call_bot/api/test_webhook_attribution.py`:

```python
"""Unitalk webhook handlers bind manager_id + contact_id from meta into contextvars,
so downstream webhook events (store/render) are attributable. No DB needed."""

from unittest.mock import AsyncMock

import pytest
import structlog
from structlog.contextvars import merge_contextvars
from structlog.testing import capture_logs

from call_bot.api.routes.call_answer import handle_call_answer
from call_bot.api.routes.call_end import handle_call_end
from call_bot.models.unitalk import CallEndPayload
from call_bot.repositories.protocols import ContactCallMarker
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.services.webhook_card_renderer import WebhookCardRenderer

_CONTACT_ID = 123
_MANAGER_TG_ID = 456


@pytest.fixture(autouse=True)
def _clean_ctx() -> None:
    structlog.contextvars.clear_contextvars()


def _end_payload() -> CallEndPayload:
    return CallEndPayload.model_validate(
        {
            "event": "CALL_END",
            "call": {
                "id": 1,
                "state": "ANSWER",
                "meta": f"{_CONTACT_ID}:{_MANAGER_TG_ID}",
                "from": "380505557182",
                "to": ["10000"],
                "secondsFullTime": 5,
                "secondsTalk": 5,
                "cause": 16,
                "direction": "OUT",
            },
        }
    )


async def test_call_end_binds_attribution() -> None:
    with capture_logs(processors=[merge_contextvars]) as logs:
        await handle_call_end(
            _end_payload(),
            call_state=AsyncMock(spec=RedisCallState),
            call_marker=AsyncMock(spec=ContactCallMarker),
            renderer=AsyncMock(spec=WebhookCardRenderer),
        )

    stored = next(e for e in logs if e["event"] == "webhook_result_stored")
    assert stored["manager_id"] == _MANAGER_TG_ID
    assert stored["contact_id"] == _CONTACT_ID


async def test_call_answer_binds_attribution() -> None:
    payload = _end_payload()
    payload = payload.model_copy(update={"event": "CALL_ANSWER"})

    with capture_logs(processors=[merge_contextvars]) as logs:
        await handle_call_answer(
            payload,
            call_state=AsyncMock(spec=RedisCallState),
            renderer=AsyncMock(spec=WebhookCardRenderer),
        )

    answered = next(e for e in logs if e["event"] == "webhook_call_answer")
    assert answered["manager_id"] == _MANAGER_TG_ID
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/call_bot/api/test_webhook_attribution.py -v`
Expected: FAIL — `webhook_result_stored` has no `manager_id` (only `contact_id`); `webhook_call_answer` has no `manager_id`.

- [ ] **Step 3: Implement — `call_end.py`**

In `handle_call_end`, immediately after `contact_id, telegram_id = ids` (currently line 91), add:

```python
    contact_id, telegram_id = ids

    # 100% capture: attribute every downstream webhook event to the manager
    # (telegram_id from meta) and the girl. No clear() needed — each ASGI
    # request runs in its own task with a copied contextvars context.
    structlog.contextvars.bind_contextvars(
        manager_id=telegram_id,
        contact_id=contact_id,
    )
```

(`structlog` is already imported in `call_end.py`.)

- [ ] **Step 4: Implement — `call_answer.py`**

In `handle_call_answer`, immediately after `contact_id, telegram_id = ids` (currently line 32), add:

```python
    contact_id, telegram_id = ids

    structlog.contextvars.bind_contextvars(
        manager_id=telegram_id,
        contact_id=contact_id,
    )
```

(`structlog` is already imported in `call_answer.py`.)

- [ ] **Step 5: Run to verify it passes**

Run: `pytest tests/call_bot/api/test_webhook_attribution.py -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add call_bot/api/routes/call_end.py call_bot/api/routes/call_answer.py tests/call_bot/api/test_webhook_attribution.py
git commit -m "feat(logging): bind manager_id+contact_id from Unitalk meta in webhook handlers"
```

---

### Task 6: Drift-lock test (`test_behaviour_capture.py`)

This is the §13 enforcement: the central capture cannot silently regress.

**Files:**
- Create: `tests/libs/logging/__init__.py`
- Create: `tests/libs/logging/test_behaviour_capture.py`

- [ ] **Step 1: Write the test**

Create `tests/libs/logging/__init__.py` (empty file):

```python
```

Create `tests/libs/logging/test_behaviour_capture.py`:

```python
"""Drift-lock: the 100% behavioural-capture wiring cannot silently regress.

Asserts (a) BehaviourLogMiddleware is wired LAST into get_global_middleware();
(b) it is actually attached to dp.update.outer_middleware with a live resolver
when Redis-backed; (c) ManagerAccessMiddleware binds manager_id+manager;
(d) LoggingContextMiddleware binds flow_run_id.
"""

import inspect
from pathlib import Path

from aiogram.fsm.storage.memory import MemoryStorage

from libs.middleware import get_global_middleware
from libs.middleware.dispatcher.behaviour_log import BehaviourLogMiddleware
from main import create_dp

_SRC = Path(__file__).resolve().parents[3]


def test_behaviour_log_is_last_global_middleware() -> None:
    mws = get_global_middleware()
    assert isinstance(mws[-1], BehaviourLogMiddleware), (
        "BehaviourLogMiddleware MUST be the last global middleware "
        "(on dp.update.outer, above ThrottleMiddleware)"
    )


def test_behaviour_log_attached_to_update_outer_chain() -> None:
    dp = create_dp(storage=MemoryStorage())
    chain = list(dp.update.outer_middleware._middlewares)
    assert any(isinstance(mw, BehaviourLogMiddleware) for mw in chain), (
        "BehaviourLogMiddleware MUST be on dp.update.outer_middleware"
    )


def test_create_dp_injects_resolver_when_redis_backed() -> None:
    """With a Redis-backed storage, create_dp builds a live contact resolver."""

    class _FakeRedisStorage(MemoryStorage):
        redis = object()  # truthy sentinel — _build_open_contact_resolver only
        # checks `getattr(storage, "redis", None) is None`

    dp = create_dp(storage=_FakeRedisStorage())
    behaviour = next(
        mw
        for mw in dp.update.outer_middleware._middlewares
        if isinstance(mw, BehaviourLogMiddleware)
    )
    assert behaviour._resolve_contact is not None


def test_manager_access_binds_manager_id_and_manager() -> None:
    src = (_SRC / "libs/middleware/feature/manager_access.py").read_text()
    assert "bind_contextvars(" in src
    assert "manager_id=user_id" in src
    assert "manager=manager.pseudonym" in src


def test_logging_context_binds_flow_run_id() -> None:
    src = (_SRC / "libs/middleware/dispatcher/logging_context.py").read_text()
    assert "flow_run_id=str(uuid4())" in src


def test_handlers_do_not_raw_log_buttons_or_messages() -> None:
    """No handler emits button_pressed / message_received / popup_shown — those
    are OWNED by the central BehaviourLogMiddleware (no double-logging)."""
    behaviour_src = inspect.getsourcefile(BehaviourLogMiddleware)
    raw_events = ('"button_pressed"', '"message_received"', '"popup_shown"')
    offenders: list[str] = []
    for project in ("call_bot", "potential", "ad_telegram", "qa"):
        root = _SRC / project
        if not root.exists():
            continue
        for path in root.rglob("*.py"):
            if str(path) == behaviour_src:
                continue
            text = path.read_text()
            if any(ev in text for ev in raw_events):
                offenders.append(str(path.relative_to(_SRC)))
    assert not offenders, f"raw capture events emitted outside the central layer: {offenders}"
```

- [ ] **Step 2: Run to verify it passes**

Run: `pytest tests/libs/logging/test_behaviour_capture.py -v`
Expected: PASS. (If `test_handlers_do_not_raw_log...` fails, a handler is double-logging — remove that raw log; capture is central.)

- [ ] **Step 3: Commit**

```bash
git add tests/libs/logging/__init__.py tests/libs/logging/test_behaviour_capture.py
git commit -m "test(logging): drift-lock for 100% behavioural-capture wiring"
```

---

### Task 7: Shared logging-events registry

**Files:**
- Create: `docs/logging-events.md`

- [ ] **Step 1: Write the registry**

Create `docs/logging-events.md`:

```markdown
# Logging events registry (analytics keys)

Event names are analytics keys — renaming breaks dashboards. This file is the
registry required by `.claude/rules/logging.md` §8. The behavioural-capture
events below are CENTRAL: emitted once by `BehaviourLogMiddleware` for EVERY
surface (обзвон / потенциальные / помощник), never by individual handlers.

## Central behavioural capture (`libs/middleware/dispatcher/behaviour_log.py`)
| Event | When | Key fields |
|---|---|---|
| `button_pressed` | any inline button (POST-phase, above throttle) | `callback_data`, `seq` |
| `message_received` | any inbound message | `text`, `content_type`, `seq` |
| `popup_shown` | a `callback.answer` toast with text was shown | `text` |
| `contact_id_resolve_failed` | the open-contact Redis read failed (WARNING) | `exc_info` |

## Standard context keys (bound in contextvars, on every event of an update)
| Key | Bound by | Meaning |
|---|---|---|
| `user_id` | `LoggingContextMiddleware` | Telegram id of the actor |
| `update_type` | `LoggingContextMiddleware` | aiogram update type |
| `flow_run_id` | `LoggingContextMiddleware` | per-update uuid4 correlating one submission's fan-out |
| `manager_id` | `ManagerAccessMiddleware` / webhook | manager's Telegram id |
| `manager` | `ManagerAccessMiddleware` | manager pseudonym |
| `contact_id` | `BehaviourLogMiddleware` (open card) / webhook | the girl the update is about |

## Surface determination for `contact_id`
`BehaviourLogMiddleware` reads the trainee's `active_tab` (single source of
truth): `obzvon` → `current_contact_id`, `potential` → `opened_contact_id`,
otherwise none. The Unitalk webhook handlers bind `contact_id` from the call meta.
```

- [ ] **Step 2: Commit**

```bash
git add docs/logging-events.md
git commit -m "docs(logging): central behavioural-events + context-keys registry"
```

---

### Task 8: Final verification

- [ ] **Step 1: Full targeted suite**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: all PASS (no regressions; new tests green).

- [ ] **Step 2: Confirm acceptance criteria (DoD)**

Verify each, by code/test:
1. `BehaviourLogMiddleware` is last in `get_global_middleware()` — `test_behaviour_log_is_last_global_middleware`.
2. callback→`button_pressed`, message→`message_received`, popup→`popup_shown`, all INFO — `test_behaviour_log.py`.
3. Every event carries `manager_id`+`manager` (managers), `flow_run_id`, `contact_id` (card open) — Tasks 1/2/3 tests + `test_manager_id_lands_on_button_pressed`.
4. Webhook `call_end`/`call_answer` carry `manager_id` from meta — `test_webhook_attribution.py`.
5. Handlers add NO raw button/message log — `test_handlers_do_not_raw_log_buttons_or_messages`.
6. `normalizer_*` and `qa_answer_sent` code UNCHANGED — `git diff --stat` shows no edits under `potential/services/llm_normalizer.py` or the qa assistant; they inherit attribution from contextvars for free.
7. Analytics/report NOT touched — no new report/funnel code in this branch.
8. Unit + drift-lock green; full suite green — Step 1.
9. No manager-facing strings, no migrations, no cross-project imports — `git diff` shows: no `_t(`, no `db/migrations/`, and `libs/middleware/dispatcher/behaviour_log.py` imports nothing from `call_bot`/`potential` (the resolver lives in `main.py`).

- [ ] **Step 3: Hand off to post-work**

This plan's Execute step ends here. Post-work (`/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`) runs in a fresh session per the cycle. No spec-pair is created: this is an infra/logging feature with NO manager-facing behaviour (governance was finalized in Part B; the registry doc is the only spec artifact).

## Self-Review (done by plan author)

- **Spec coverage:** All 9 acceptance criteria map to tasks (1→Task1, 2→Task3, 3→Tasks1/2/3, 4→Task5, 5→Task6, 6→verified Task8, 7→verified Task8, 8→Tasks3/6/8, 9→Task8). Part B governance already shipped.
- **Type consistency:** `ContactResolver` defined in `behaviour_log.py`, re-exported and consumed in `__init__.py` and `main.py`; `_resolve_contact` attribute name used consistently in the middleware and the drift-lock. `resolve_open_contact` param name consistent across `get_global_middleware` and `create_dp`.
- **No placeholders:** every code/test step shows complete code and exact commands.
- **Known interaction:** Task 4 deliberately updates two pre-existing chain/count tests (`test_middleware_discovery`, `test_content_filter_chain_order`) that would otherwise break — they are part of the task, not collateral.
```