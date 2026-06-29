# Stale Flow Buttons + Banner-Classifier Polish — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task IN MAIN CONTEXT (subagents FORBIDDEN per `.claude/rules/development-plan.md`). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dead `[✏️][◀][✅]` buttons on expired normalization notes get a keyboard strip + «session expired» notice; the banner classifier stops mapping bare `limit`/`rate` to `rate_limit`; `ClassifiedError.of` is deleted; `RedisSessionStore.surface` becomes a `Literal`.

**Architecture:** Two touch points for the stale buttons (the existing stale branch in `handle_edit_callback` for `✏️`, a NEW catch-all sub-router included LAST in `register_all` for `◀`/`✅`) — aiogram tries sub-routers in include order and every live CANCEL/CONFIRM handler is state-filtered, so the catch-all only ever sees clicks no live flow claimed. Items 2–4 are one-line/local edits in `libs/`.

**Tech Stack:** aiogram 3.x routers, structlog, pytest-asyncio (auto mode), source-grep drift-locks.

**Design:** `docs/plans/2026-06-10-stale-flow-buttons-polish-design.md` (read it first — §2 decisions, §4 edge cases, §7 test map).

---

## Read before executing — audit trail (mandated by `.claude/rules/development-plan.md`)

Skills READ (in main context, this Plan session):
1. `python-design-patterns` — phase adds a router-factory module and deletes a vestigial second constructor; confirmed "functions first, no unnecessary abstraction" (the catch-all is a module-level handler + a tiny factory, no class).
2. `python-layered-architecture` — new module placement: `handlers/stale_flow_button.py` follows the existing one-router-per-flow file pattern; handler stays thin (strip + notice, no service — there is no business logic).
3. `python-idioms` — guard clauses, `contextlib.suppress`, no new anti-idioms.
4. `async-python-patterns` — handler is plain async, no new tasks/fire-and-forget added; nothing to supervise.
5. `error-handling-patterns` — suppression scope: ONLY the strip suppresses `TelegramBadRequest`; a failed notice send propagates to `TelegramErrorMiddleware` (design edge 5) — matches the handler error matrix.
6. `telegram-features` — dispatch order confirmed: router's own handlers fire before sub-routers; sub-routers tried in include order; first non-UNHANDLED wins — this is the entire safety argument for "included LAST".
7. `python-testing-strategies` — AsyncMock handler tests, parametrize, AAA, one concept per test.
8. `structured-logging` — new INFO business event `normalizer_stale_flow_button` (snake_case, structured kwargs); `capture_logs()` usage.
9. `test-quality` — classifier tests are mutation-shaped: every NEW keyword gets a positive case, every formerly-matching shape gets a negative case.

Skills SKIPPED (with proof):
1. `python-performance` — catch-all sits at the very END of the dispatch chain, reached only by unclaimed clicks; no data structures, no hot path (design §8).
2. `postgres-patterns` — File Map has no DB/migrations/SQL.
3. `fastapi-patterns` — no API routes touched.
4. `docker-patterns` — no Dockerfile/compose changes.
5. `docker-networking-images` — no networking/images.
6. `redis-patterns` — the only `redis`-adjacent edit is a type annotation on `RedisSessionStore.__init__`; zero Redis logic changes.

## Spec re-review ("what result did we miss?")

Walked the design's 11 edge cases against the drafted specs; every manager-visible outcome is covered:
- stale `✏️` / `◀` / `✅` → ONE uniform outcome (strip + notice) — manager spec §2.9 (Task 8);
- repeat taps on OTHER old messages → same notice each time (idempotent) — covered in §2.9 wording;
- nothing saved/lost (note never confirmed) — covered in §2.9;
- strip failure (too-old message) → notice still goes out — system-spec contract only (manager doesn't need it);
- live flows unchanged; cross-flow `◀` while a DIFFERENT flow is live = pre-existing semantics, OUT of scope (design edge 1, §9);
- classifier item: NO manager-facing text changes → manager spec untouched for it; system specs only.
Missed-nothing check: all `fls:` buttons route through exactly the two touch points (parent edit handler claims every EDIT; state-filtered handlers claim every live CANCEL/CONFIRM; the catch-all gets the rest) — there is no third path.

## Verified code facts (this session, 2026-06-10)

- `ClassifiedError.of` has 6 call sites, ALL inside `libs/templates/claude_banners.py::classify_error`; zero uses in tests or other prod code.
- `popup_session_expired()` lives at `potential/features/potential_pipeline/templates/main_card.py:153` — `⚠️ Сессия истекла, начни заново` / `⚠️ Sessiya tugadi, qaytadan boshla`.
- `register_all` currently ends with `parent.include_router(create_flight_reschedule_router())` (`handlers/__init__.py:353`).
- `handle_edit_callback` (`potential/flows/text_input_cli.py:386`) already strips markup first, then silently returns on a dead state.
- Handler modules inside `handlers/` import `MainCardTemplates` at module top level (e.g. `card.py`) — the import cycle exists ONLY for `potential/flows/text_input_cli.py` (templates → pipeline handlers → that module), so the NEW handler module imports it normally; the lazy import is needed ONLY in touch point 1.
- The manager spec's strings section is now `## All strings (RU / UZ)` (renamed from «Все строки» in 509981e6) — the design doc predates the rename; use the NEW heading.
- `surface=` call sites: `potential/providers/normalizer.py:49,62` (`"norm"`), `qa/providers/qa_provider.py:27` (`"qa"`). No test constructs an invalid literal.
- Tests construct the exception as `TelegramBadRequest(method=MagicMock(), message="...")`.
- No new Telegram API methods are introduced (`send_message`, `edit_message_reply_markup` already in prod + mock) → NO mock-server parity work.

**Test scope:** `pytest tests/call_bot/ tests/libs/ tests/potential/` (~15s). Timezone: none. Claude budget: none (no Claude calls added/changed; credit/usage-limit keywords untouched — the $200-pool banner classifies via check #4).

---

### Task 1: Classifier — `rate_limit` requires a rate-limit-shaped error

**Files:**
- Modify: `libs/templates/claude_banners.py:107-108`
- Test: `tests/libs/templates/test_claude_banners.py`

- [ ] **Step 1: Write the failing test** — append to `tests/libs/templates/test_claude_banners.py`:

```python
@pytest.mark.parametrize(
    "error_text, category",
    [
        # Rate-limit-shaped errors keep classifying as rate_limit.
        ("rate limit exceeded", "rate_limit"),
        ("rate_limit_error", "rate_limit"),
        ("ratelimited by upstream", "rate_limit"),
        ("HTTP 429", "rate_limit"),
        # Bare `limit` / bare `rate` are NOT rate limits — they must fall to
        # `unknown` so banner_or() shows the surface's own honest fallback
        # instead of «Лимит запросов исчерпан» (design §2.2).
        ("buffer limit exceeded", "unknown"),
        ("memory limit hit", "unknown"),
        ("transfer rate too low", "unknown"),
    ],
)
def test_rate_limit_requires_rate_limit_shaped_error(
    error_text: str, category: str
) -> None:
    assert ClaudeBannerTemplates.classify_error(error_text).category == category
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/libs/templates/test_claude_banners.py::test_rate_limit_requires_rate_limit_shaped_error -v`
Expected: the three `unknown` cases FAIL (currently classified `rate_limit`); the four positive cases pass.

- [ ] **Step 3: Implement** — in `classify_error`, replace check #3:

```python
        if any(s in low for s in ("rate limit", "rate_limit", "ratelimit", "429")):
            return ClassifiedError.of(ClaudeBannerTemplates.error_limit(), "rate_limit")
```

(`ClassifiedError.of` is still alive here — Task 2 deletes it.) Also update the order comment above the chain: `#3 rate/limit` → `#3 rate-limit-shaped`. Do NOT touch check #4 (`credit` / `usage limit`) — the $200/mo Agent-SDK pool exhaustion banner classifies through it.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/libs/templates/test_claude_banners.py -v`
Expected: ALL pass — including the pre-existing `("rate limited", "rate_limit")` (substring `rate limit` still matches), `test_usage_limit_resolves_to_credit_not_rate`, and the order/case-insensitivity tests.

- [ ] **Step 5: Commit**

```bash
git add libs/templates/claude_banners.py tests/libs/templates/test_claude_banners.py
git commit -m "fix(libs): classifier rate_limit requires a rate-limit-shaped error

Bare 'limit'/'rate' (e.g. 'buffer limit exceeded') no longer shows the
'request limit, try later' banner — falls to unknown -> the surface's own
fallback via banner_or. credit/usage-limit keywords (check #4) untouched."
```

---

### Task 2: Delete `ClassifiedError.of`

**Files:**
- Modify: `libs/templates/claude_banners.py:33-35` (delete) + the 6 construction sites in `classify_error`
- Test: `tests/libs/templates/test_claude_banners.py`

- [ ] **Step 1: Write the failing test** — append (and add `ClassifiedError` to the file's import from `libs.templates.claude_banners`):

```python
def test_classified_error_has_no_of_constructor() -> None:
    # The vestigial second constructor existed only to derive `severity`
    # (deleted in claude-sdk-memory). One spelling of construction only.
    assert not hasattr(ClassifiedError, "of")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/libs/templates/test_claude_banners.py::test_classified_error_has_no_of_constructor -v`
Expected: FAIL (`of` exists).

- [ ] **Step 3: Implement** — delete the `of` classmethod from `ClassifiedError`; rewrite all 6 sites in `classify_error` to the keyword constructor, e.g.:

```python
        if any(s in low for s in ("auth", "credential", "api key", "oauth")):
            return ClassifiedError(text=ClaudeBannerTemplates.error_auth(), category="auth")
        if "credit" in low or "usage limit" in low:
            return ClassifiedError(
                text=ClaudeBannerTemplates.error_credit_limit(), category="credit_limit"
            )
        if "overloaded" in low or "503" in low or "529" in low:
            return ClassifiedError(
                text=ClaudeBannerTemplates.error_server(), category="server_overloaded"
            )
        if "timeout" in low:
            return ClassifiedError(text=ClaudeBannerTemplates.error_timeout(), category="timeout")
        if any(s in low for s in ("rate limit", "rate_limit", "ratelimit", "429")):
            return ClassifiedError(text=ClaudeBannerTemplates.error_limit(), category="rate_limit")
        return ClassifiedError(text=ClaudeBannerTemplates.error_server(), category="unknown")
```

(Wrap lines to the project's line length where needed.)

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/libs/templates/test_claude_banners.py tests/potential/flows/test_normalizer_lifecycle_driftlock.py -v`
Expected: ALL pass (the lifecycle drift-lock greps `claude_banners.py` for `logger.error(event` / absence of `_SEVERITY` — unaffected).

- [ ] **Step 5: Commit**

```bash
git add libs/templates/claude_banners.py tests/libs/templates/test_claude_banners.py
git commit -m "refactor(libs): drop ClassifiedError.of — one constructor spelling"
```

---

### Task 3: `type Surface = Literal["qa", "norm"]`

**Files:**
- Modify: `libs/services/redis_session_store.py:36`

- [ ] **Step 1: Implement** — in `libs/services/redis_session_store.py`, add to the imports `from typing import Literal`, then above the class:

```python
type Surface = Literal["qa", "norm"]
```

and change the constructor signature:

```python
    def __init__(self, r: redis.Redis, *, surface: Surface) -> None:
```

A docstring-adjacent comment is warranted (this is the constraint the code can't show): a future third Claude surface adds its literal HERE — the alternative (free-form strings) nearly caused a silent memory split between the two normalizer providers. Place it on the `type Surface` line:

```python
# A typo'd surface would silently split a manager's memory into two disjoint
# namespaces (both normalizer providers must spell "norm" identically). A new
# Claude surface = add its literal here.
type Surface = Literal["qa", "norm"]
```

- [ ] **Step 2: Verify with mypy**

Run: `uv run mypy libs/services/redis_session_store.py potential/providers/normalizer.py qa/providers/qa_provider.py`
Expected: clean (string literals `"norm"` / `"qa"` at the three call sites narrow fine).

- [ ] **Step 3: Run the store/provider tests**

Run: `pytest tests/libs/services/ tests/potential/ -q -k "session_store or provider"`
then the safety net: `pytest tests/libs/ -q`
Expected: PASS — no runtime behaviour change; tests construct with valid literals.

- [ ] **Step 4: Commit**

```bash
git add libs/services/redis_session_store.py
git commit -m "refactor(libs): Literal Surface type on RedisSessionStore — typo becomes a mypy error"
```

---

### Task 4: Stale `✏️` — notice + log in `handle_edit_callback`'s stale branch

**Files:**
- Modify: `potential/flows/text_input_cli.py:386-397` (`handle_edit_callback`)
- Test: `tests/potential/flows/test_text_input_cli.py` (class `TestHandleEditCallback`)

- [ ] **Step 1: Write the failing tests** — append to `TestHandleEditCallback`:

```python
    async def test_stale_state_sends_session_expired_notice(self) -> None:
        # FSM expired (Redis TTL / restart / /start mid-dialog): the strip
        # already happens; without a reply the manager hits a dead end.
        from potential.features.potential_pipeline.templates.main_card import (
            MainCardTemplates,
        )

        cb = AsyncMock()
        cb.message = AsyncMock()
        cb.from_user = MagicMock()
        cb.from_user.id = 42
        cb.bot = AsyncMock()
        state = AsyncMock()
        state.get_state.return_value = None
        with capture_logs() as logs:
            await handle_edit_callback(cb, state)
        cb.message.edit_reply_markup.assert_awaited_once_with(reply_markup=None)
        cb.bot.send_message.assert_awaited_once_with(
            chat_id=42, text=MainCardTemplates.popup_session_expired()
        )
        state.set_state.assert_not_awaited()
        events = [e for e in logs if e["event"] == "normalizer_stale_flow_button"]
        assert events
        assert events[0]["step"] == "edit"
        assert events[0]["fsm_state"] is None

    async def test_stale_foreign_state_also_notices(self) -> None:
        # A state exists but is not waiting_llm_review — still a dead screen
        # (design edge 9: a LIVE ✏️ exists only while the state IS the
        # matching waiting_llm_review).
        cb = AsyncMock()
        cb.message = AsyncMock()
        cb.from_user = MagicMock()
        cb.from_user.id = 42
        cb.bot = AsyncMock()
        state = AsyncMock()
        state.get_state.return_value = "OtherSG:waiting_input"
        await handle_edit_callback(cb, state)
        cb.bot.send_message.assert_awaited_once()
        state.set_state.assert_not_awaited()
```

(`capture_logs` is already imported in this file; `MagicMock` too.)

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/potential/flows/test_text_input_cli.py::TestHandleEditCallback -v`
Expected: the two new tests FAIL on `cb.bot.send_message.assert_awaited_once...` (current code silently returns); `test_removes_buttons_and_sets_waiting_input` still passes.

- [ ] **Step 3: Implement** — replace the stale branch in `handle_edit_callback`:

```python
async def handle_edit_callback(
    cb: CallbackQuery,
    state: FSMContext,
) -> None:
    assert cb.message is not None
    with contextlib.suppress(TelegramBadRequest):
        await cb.message.edit_reply_markup(reply_markup=None)  # type: ignore[union-attr]
    current = await state.get_state()
    if current is None or "waiting_llm_review" not in current:
        # Stale screen — the flow behind this button is dead (FSM TTL, /start
        # mid-dialog, restart). The strip above already removed the keyboard;
        # without a reply the manager is left in dead silence (logging.md §5).
        assert cb.from_user is not None
        assert cb.bot is not None
        logger.info(
            "normalizer_stale_flow_button",
            tid=cb.from_user.id,
            step="edit",
            fsm_state=current,
        )
        # Lazy import: the templates package pulls in the pipeline handlers,
        # which import back into this module (cycle at import time) — same as
        # the normalizer_confirm_missing_contact guard.
        from potential.features.potential_pipeline.templates.main_card import (
            MainCardTemplates,
        )

        await cb.bot.send_message(
            chat_id=cb.from_user.id, text=MainCardTemplates.popup_session_expired()
        )
        return
    input_state = current.replace("waiting_llm_review", "waiting_input")
    await state.set_state(input_state)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/potential/flows/test_text_input_cli.py -v`
Expected: ALL pass (the live-path test is the lock that live behaviour is unchanged).

- [ ] **Step 5: Commit**

```bash
git add potential/flows/text_input_cli.py tests/potential/flows/test_text_input_cli.py
git commit -m "fix(potential): stale [✏️] on an expired note sends the session-expired notice

Previously the keyboard vanished and the bot went silent — a dead end until
/start (logging.md §5 violation). Now: strip (already there) + notice + INFO
event normalizer_stale_flow_button."
```

---

### Task 5: Catch-all router for stale `◀` / `✅`

**Files:**
- Create: `potential/features/potential_pipeline/handlers/stale_flow_button.py`
- Test: `tests/potential/features/potential_pipeline/handlers/test_stale_flow_button.py` (NEW)

- [ ] **Step 1: Write the failing tests** — create the test file:

```python
"""Stale `fls:` catch-all — strip + session-expired notice (design §2.1).

Direct handler invocation (handlers.md §28 pattern) — the include-order
drift-lock lives in Task 6 below in this same file.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.exceptions import TelegramBadRequest
from structlog.testing import capture_logs

from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from potential.features.potential_pipeline.handlers.stale_flow_button import (
    on_stale_flow_button,
)
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)


def _make_cb() -> AsyncMock:
    cb = AsyncMock()
    cb.from_user = MagicMock()
    cb.from_user.id = 42
    cb.bot = AsyncMock()
    cb.message = MagicMock()
    cb.message.message_id = 777
    return cb


class TestOnStaleFlowButton:
    @pytest.mark.parametrize(
        "step", [FlowStepAction.CANCEL, FlowStepAction.CONFIRM]
    )
    async def test_strips_markup_and_sends_notice(
        self, step: FlowStepAction
    ) -> None:
        cb = _make_cb()
        state = AsyncMock()
        state.get_state.return_value = None
        await on_stale_flow_button(cb, state, FlowStepCb(step=step))
        cb.bot.edit_message_reply_markup.assert_awaited_once_with(
            chat_id=42, message_id=777, reply_markup=None
        )
        cb.bot.send_message.assert_awaited_once_with(
            chat_id=42, text=MainCardTemplates.popup_session_expired()
        )

    async def test_logs_business_event(self) -> None:
        cb = _make_cb()
        state = AsyncMock()
        state.get_state.return_value = "DeadSG:waiting_end_date"
        with capture_logs() as logs:
            await on_stale_flow_button(
                cb, state, FlowStepCb(step=FlowStepAction.CANCEL)
            )
        events = [e for e in logs if e["event"] == "normalizer_stale_flow_button"]
        assert events
        assert events[0]["step"] == "cancel"
        assert events[0]["fsm_state"] == "DeadSG:waiting_end_date"
        assert events[0]["tid"] == 42

    async def test_strip_failure_still_sends_notice(self) -> None:
        # Edge 4: message too old / already edited — the notice is the
        # load-bearing part.
        cb = _make_cb()
        cb.bot.edit_message_reply_markup.side_effect = TelegramBadRequest(
            method=MagicMock(), message="message can't be edited"
        )
        state = AsyncMock()
        state.get_state.return_value = None
        await on_stale_flow_button(cb, state, FlowStepCb(step=FlowStepAction.CANCEL))
        cb.bot.send_message.assert_awaited_once()

    async def test_inaccessible_message_skips_strip_sends_notice(self) -> None:
        cb = _make_cb()
        cb.message = None
        state = AsyncMock()
        state.get_state.return_value = None
        await on_stale_flow_button(
            cb, state, FlowStepCb(step=FlowStepAction.CONFIRM)
        )
        cb.bot.edit_message_reply_markup.assert_not_awaited()
        cb.bot.send_message.assert_awaited_once()

    async def test_does_not_touch_fsm(self) -> None:
        # Nothing to clean — the flow is already dead; clearing could wipe a
        # DIFFERENT live flow's scratch.
        cb = _make_cb()
        state = AsyncMock()
        state.get_state.return_value = None
        await on_stale_flow_button(cb, state, FlowStepCb(step=FlowStepAction.CANCEL))
        state.set_state.assert_not_awaited()
        state.clear.assert_not_awaited()
        state.update_data.assert_not_awaited()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/potential/features/potential_pipeline/handlers/test_stale_flow_button.py -v`
Expected: FAIL at import — `stale_flow_button` module does not exist.

- [ ] **Step 3: Implement** — create `potential/features/potential_pipeline/handlers/stale_flow_button.py`:

```python
"""Catch-all for stale flow-step buttons — `fls:` clicks no live flow claimed.

A confirm card / error banner / ❓ screen can outlive its flow (/start
mid-dialog, FSM Redis TTL 7 d, bot restart). Live flows always claim their
clicks first: every CANCEL/CONFIRM handler is state-filtered (handlers.md §34,
drift-locked) and the parent-level edit handler claims every EDIT — so a click
reaching this router belongs to a DEAD flow. Strip the lying keyboard
(best-effort), send the session-expired notice (logging.md §5 — no silent dead
end). MUST be the FINAL include_router in register_all: aiogram tries
sub-routers in include order (include-order drift-locked in
tests/.../test_stale_flow_button.py).
"""

from __future__ import annotations

import contextlib

import structlog
from aiogram import Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from libs.flows.text_input_llm import FlowStepCb
from potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)

logger = structlog.get_logger(__name__)


async def on_stale_flow_button(
    cb: CallbackQuery,
    state: FSMContext,
    callback_data: FlowStepCb,
) -> None:
    assert cb.from_user is not None
    assert cb.bot is not None
    fsm_state = await state.get_state()
    logger.info(
        "normalizer_stale_flow_button",
        tid=cb.from_user.id,
        step=callback_data.step.value,
        fsm_state=fsm_state,
    )
    # Strip is best-effort (message may be too old / already edited) and is
    # skipped for an inaccessible message; the notice is the load-bearing part.
    if cb.message is not None:
        with contextlib.suppress(TelegramBadRequest):
            await cb.bot.edit_message_reply_markup(
                chat_id=cb.from_user.id,
                message_id=cb.message.message_id,
                reply_markup=None,
            )
    await cb.bot.send_message(
        chat_id=cb.from_user.id, text=MainCardTemplates.popup_session_expired()
    )
    # Deliberately NO FSM cleanup (the flow is already dead; clearing could
    # wipe a different live flow's scratch) and NO message delete (the note
    # text is the manager's context — only the buttons lie). The click is
    # answered by the global CallbackAnswerMiddleware(pre=True).


def create_stale_flow_button_router() -> Router:
    router = Router(name="stale_flow_button")
    # NO step filter, NO StateFilter — by include order this only ever sees
    # clicks every live (state-filtered) handler already declined.
    router.callback_query.register(on_stale_flow_button, FlowStepCb.filter())
    return router
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/potential/features/potential_pipeline/handlers/test_stale_flow_button.py -v`
Expected: ALL pass.

- [ ] **Step 5: Commit**

```bash
git add potential/features/potential_pipeline/handlers/stale_flow_button.py tests/potential/features/potential_pipeline/handlers/test_stale_flow_button.py
git commit -m "feat(potential): stale-flow-button catch-all router — strip + session-expired notice"
```

---

### Task 6: Wire the catch-all LAST in `register_all` + include-order drift-lock

**Files:**
- Modify: `potential/features/potential_pipeline/handlers/__init__.py`
- Test: `tests/potential/features/potential_pipeline/handlers/test_stale_flow_button.py` (append)

- [ ] **Step 1: Write the failing drift-lock** — append to the test file:

```python
def test_stale_catch_all_is_last_include() -> None:
    # Edge 8: included EARLIER than a flow router it would steal live clicks
    # (aiogram tries sub-routers in include order). Source-grep lock, mirrors
    # the emitted-kinds lock style.
    import pathlib
    import re

    src = pathlib.Path(
        "potential/features/potential_pipeline/handlers/__init__.py"
    ).read_text()
    includes = re.findall(r"include_router\((create_\w+)\(\)\)", src)
    assert includes, "no include_router calls found in register_all"
    assert includes[-1] == "create_stale_flow_button_router", (
        "create_stale_flow_button_router() must be the LAST include_router in "
        f"register_all; last is {includes[-1]!r}"
    )


def test_stale_catch_all_has_no_narrowing_filters() -> None:
    # The catch-all must stay a catch-all: a step filter or StateFilter would
    # reopen a silent dead end for the excluded shape.
    import pathlib

    src = pathlib.Path(
        "potential/features/potential_pipeline/handlers/stale_flow_button.py"
    ).read_text()
    assert "StateFilter" not in src
    assert "F.step" not in src
```

- [ ] **Step 2: Run to verify the order lock fails**

Run: `pytest tests/potential/features/potential_pipeline/handlers/test_stale_flow_button.py -v`
Expected: `test_stale_catch_all_is_last_include` FAILS (last include is `create_flight_reschedule_router`); the no-narrowing test passes already.

- [ ] **Step 3: Implement** — in `handlers/__init__.py`: add the import (alphabetically it lands near the `search` import; ruff/isort will place it):

```python
from potential.features.potential_pipeline.handlers.stale_flow_button import (
    create_stale_flow_button_router,
)
```

and at the very end of `register_all`, after `parent.include_router(create_flight_reschedule_router())`:

```python
    # Stale flow-step catch-all — MUST remain the LAST include_router: aiogram
    # tries sub-routers in include order; every live CANCEL/CONFIRM handler is
    # state-filtered (handlers.md §34), so only orphaned `fls:` clicks reach it
    # (drift-locked by test_stale_flow_button.py).
    parent.include_router(create_stale_flow_button_router())
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/potential/features/potential_pipeline/handlers/test_stale_flow_button.py tests/potential/features/potential_pipeline/handlers/test_cancel_handlers_have_state_filter.py -v`
Expected: ALL pass. (The §34 StateFilter drift-lock matters: it is the standing guarantee that live flows keep claiming their clicks before the catch-all. Note: `stale_flow_button.py` does not match its globs — `*_flow.py` etc. — and contains no `FlowStepAction.CANCEL` decorator token anyway.)

- [ ] **Step 5: Run the full default suite** (live flows untouched — the per-flow cancel/confirm tests are the lock):

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: PASS (known pre-existing `call_bot_db` xdist flake: if a DB-group test fails, re-run it alone before treating as real).

- [ ] **Step 6: Commit**

```bash
git add potential/features/potential_pipeline/handlers/__init__.py tests/potential/features/potential_pipeline/handlers/test_stale_flow_button.py
git commit -m "feat(potential): wire stale-flow-button catch-all LAST in register_all + include-order drift-lock"
```

---

### Task 7: Logging-events registries

**Files:**
- Modify: `docs/potential/system/logging-events.md` (normalizer table, after the `normalizer_confirm_missing_contact` row at line ~40)
- Modify: `docs/logging-events.md` (the «Claude engine — Agent SDK session memory» table)

- [ ] **Step 1: Add the row to `docs/potential/system/logging-events.md`:**

```markdown
| `normalizer_stale_flow_button` | INFO | `potential.flows.text_input_cli` + `potential.features.potential_pipeline.handlers.stale_flow_button` | `tid`, `step` (`edit` \| `cancel` \| `confirm`), `fsm_state` (the dead state or `None`) — a button on an EXPIRED note was pressed: keyboard stripped (best-effort), session-expired notice sent |
```

- [ ] **Step 2: Add the row to `docs/logging-events.md`** (Claude engine table, after the `normalizer_cancel_kill_failed / …` row):

```markdown
| `normalizer_stale_flow_button` | INFO | a stale `[✏️/◀/✅]` click on an expired note — keyboard stripped, session-expired notice sent (no save, no loss) |
```

- [ ] **Step 3: Commit**

```bash
git add docs/logging-events.md docs/potential/system/logging-events.md
git commit -m "docs(logging): register normalizer_stale_flow_button event"
```

---

### Task 8 (FINAL): Spec sync — manager + system pairs

**Files:**
- Modify: `docs/potential/llm-normalization.md` (MANAGER → Skill)
- Modify: `docs/potential/system/llm-normalization.md` (SYSTEM)
- Modify: `docs/potential/system/normalizer/potential-normalizer-lifecycle.md` (SYSTEM)

Manager-spec language rules apply: English prose/mock-ups; RU/UZ ONLY in the strings tables; Uzbek VERBATIM from `main_card.py:158-160`; ONE STRING = ONE TABLE per skill (the pair also exists in `terminal.md` / `main-card-buttons.md` — cross-SKILL repetition is existing practice and allowed).

- [ ] **Step 1: Manager spec** — in `docs/potential/llm-normalization.md`, insert a new subsection after §2.8:

```markdown
### 2.9. Buttons on an expired note

A message with `[✅ Confirm] [✏️ Edit] [◀ Cancel]` (or an error banner / ❓
question with its buttons) can outlive its dialog — the manager pressed /start
mid-note, paused for days, or the bot restarted. Pressing ANY button on such an
expired note gives one uniform outcome: the buttons disappear from that message
and the bot sends the session-expired notice (verbatim in the §"Notices" table
below). Nothing is saved and nothing is lost — the note was never confirmed.
The manager re-opens the card and starts the action again. Other old messages
may still show buttons; each tap gets the same notice.
```

and add a new group to `## All strings (RU / UZ)` (after **Status**, before **Spam-block / wrong-type replies**):

```markdown
**Notices**

| RU | UZ |
|---|---|
| `⚠️ Сессия истекла, начни заново` | `⚠️ Sessiya tugadi, qaytadan boshla` |
```

Before writing, re-verify the pair against code: `grep -A4 "popup_session_expired" potential/features/potential_pipeline/templates/main_card.py`.

- [ ] **Step 2: System spec** — in `docs/potential/system/llm-normalization.md`:
  - Add to the «Screens ↔ files» table:

```markdown
| Stale flow-step catch-all (dead `fls:` clicks) | `potential/features/potential_pipeline/handlers/stale_flow_button.py` (`on_stale_flow_button`, `create_stale_flow_button_router`) — included LAST in `register_all` |
```

  - Add a new section after «Error categories & banners»:

```markdown
## Stale flow buttons (dead `fls:` clicks)

A confirm card / banner / ❓ screen outlives its flow on `/start` mid-dialog,
FSM Redis TTL (7 d), or a restart. The three buttons used to die three ways:
`✏️` stripped the keyboard then silently returned; `◀`/`✅` matched NO handler
(every live CANCEL/CONFIRM is state-filtered — handlers.md §34, drift-locked).

ONE behaviour now, two touch points:
1. `✏️` — the stale branch of `handle_edit_callback`
   (`potential/flows/text_input_cli.py`): state is `None` or not
   `waiting_llm_review` → strip (already there) + send
   `MainCardTemplates.popup_session_expired()` (lazy import — templates→handlers
   →this-module cycle) + `normalizer_stale_flow_button` (INFO).
2. `◀`/`✅` — `create_stale_flow_button_router()`: single handler on a bare
   `FlowStepCb.filter()` (no step filter, no StateFilter), included as the
   FINAL `include_router` of `register_all`. aiogram dispatches the parent's
   own handlers first (the edit handler claims every EDIT), then sub-routers in
   include order — every live state-filtered handler claims its click before
   the catch-all, so it only ever sees orphaned clicks. Include-order +
   no-narrowing-filters drift-locks:
   `tests/potential/features/potential_pipeline/handlers/test_stale_flow_button.py`.

Contract: strip the clicked message's keyboard (best-effort, suppress
`TelegramBadRequest`; skipped when `cb.message is None`) → send the notice (the
load-bearing part; a failed send propagates to `TelegramErrorMiddleware`). NO
FSM cleanup (the flow is dead; clearing could wipe a different live flow's
scratch), NO message delete (the note text is the manager's context). The
`NormalizerKillMiddleware` stop/clear housekeeping that now runs on a stale
`fls:cancel` is a no-op on a dead flow — harmless. Cross-flow case (a DIFFERENT
flow is live and an OLD message's `◀` is tapped): the live flow's cancel
handler fires — pre-existing shared-callback semantics, unchanged.
```

- [ ] **Step 3: Lifecycle spec** — in `docs/potential/system/normalizer/potential-normalizer-lifecycle.md`, edit error-matrix row #3 (line ~107):

```markdown
| 3 | `rate_limit` | `rate limit` / `rate_limit` / `ratelimit` / `429` | request limit reached, try later | `[✏️][◀]` |
```

and add below the matrix (or extend the order note): `Bare `limit` / bare `rate` (e.g. "buffer limit exceeded") is NOT a rate limit — falls to #6 `unknown` → the surface's own fallback via `banner_or`.`
Then `grep -n "ClassifiedError.of\|\.of(" docs/potential/system/normalizer/potential-normalizer-lifecycle.md` — if any mention exists, rewrite it to the direct constructor; if none, no edit.

- [ ] **Step 4: Run the docs drift-locks + line cap check**

Run: `pytest tests/libs/docs/ -q && wc -l docs/potential/llm-normalization.md`
Expected: PASS; file stays well under 500 lines (~220).

- [ ] **Step 5: Full default suite**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add docs/potential/llm-normalization.md docs/potential/system/llm-normalization.md docs/potential/system/normalizer/potential-normalizer-lifecycle.md
git commit -m "docs(potential): spec sync — expired-note buttons outcome + classifier rate_limit substrings"
```

---

## Out of scope (do NOT do — design §9)

- Per-flow ids in `fls:` callbacks (cross-flow cancel semantics).
- `CliSaveContext.cli_msg_ids` tuple-freeze; `_normalization_task` banner/state reorder — both REJECTED in claude-sdk-memory post-work; do not resurrect.
- Any change to banner TEXTS or the classification ORDER (#5→#4→#1→#2→#3→#6).
- `qa/` and `call_bot/` are untouched.
- `.claude/rules/*` / `CLAUDE.md` are NOT editable (the backlog row's Plan column stays «—» until the owner updates it; the row itself is deleted only at phase completion).

## Verification checklist (end of Execute)

- [ ] `pytest tests/call_bot/ tests/libs/ tests/potential/` green.
- [ ] `uv run mypy libs/services/redis_session_store.py potential/providers/normalizer.py qa/providers/qa_provider.py` clean.
- [ ] `grep -rn "ClassifiedError.of" --include="*.py" .` → zero hits.
- [ ] Both spec pairs match shipped code 100% (re-read after the code lands).
- [ ] Handoff message → `/clear` → Post-work session (`/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`).
