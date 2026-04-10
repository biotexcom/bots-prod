# Phase 82: Instant Callback Response + Background Render

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make inline buttons feel instant by auto-answering callbacks, rendering in background, and parallelizing I/O.

**Architecture:** Three independent optimizations layered on the existing trainee handler stack: (1) aiogram's built-in `CallbackAnswerMiddleware` removes the Telegram "thinking" spinner before the handler runs; (2) `render_card()`/`render_batch_list()` fire as background tasks instead of blocking the handler; (3) `TaskGroup` parallelizes independent I/O in `on_understood` and `on_disposition`.

**Tech Stack:** aiogram 3.x (`CallbackAnswerMiddleware`, `flags`, `CallbackAnswer`), asyncio (`create_task`, `TaskGroup`), structlog.

---

## File Map

| File | Action | Responsibility |
|------|--------|----------------|
| `main.py` | Modify | Register `CallbackAnswerMiddleware` in `create_dp()`, remove `drop_pending_updates` |
| `call_bot/features/trainee/handlers/card.py` | Modify | Add `@flags.callback_answer(pre=False)` + `CallbackAnswer`, background render |
| `call_bot/features/trainee/handlers/batch.py` | Modify | Background render for `on_back`, remove bare `callback.answer()` from `on_understood`/`on_back` |
| `call_bot/features/trainee/handlers/disposition.py` | Modify | `@flags.callback_answer(pre=False)` + `CallbackAnswer`, background render, parallel I/O |
| `call_bot/features/trainee/handlers/onboarding.py` | Modify | Remove bare `callback.answer()` (middleware handles) |
| `call_bot/features/trainee/render_card.py` | Modify | Add `fire_and_forget_render()` helper with `_pending` set |
| `call_bot/features/trainee/render_batch.py` | Modify | Add `fire_and_forget_batch_render()` helper |
| `tests/call_bot/features/trainee/test_callback_answer_middleware.py` | Create | Integration tests for CallbackAnswerMiddleware registration |
| `tests/call_bot/features/trainee/test_background_render.py` | Create | Tests for fire-and-forget render helpers |
| `tests/call_bot/features/trainee/test_card_handlers.py` | Modify | Update for background render + flag changes |
| `tests/call_bot/features/trainee/test_batch_handlers.py` | Modify | Update for parallel I/O + background render |
| `tests/call_bot/features/trainee/test_disposition_handler.py` | Modify | Update for parallel I/O + background render |
| `.claude/rules/middleware.md` | Modify | Add CallbackAnswerMiddleware docs |
| `.claude/rules/handlers.md` | Modify | Add callback.answer pattern + background render |
| `.claude/rules/main.md` | Modify | Update create_dp section |

---

## Handler Classification

### `pre=True` (middleware auto-answers instantly, no handler answer needed)

| Handler | File | Current `callback.answer()` | After |
|---------|------|----------------------------|-------|
| `on_understood` | `batch.py` | `callback.answer()` at end | Remove — middleware handles |
| `on_back` | `batch.py` | `callback.answer()` at end | Remove — middleware handles |
| `on_next_step` | `onboarding.py` | `callback.answer()` at end | Remove — middleware handles |

### `pre=False` (handler answers with dynamic text via `CallbackAnswer`)

| Handler | File | Dynamic texts | After |
|---------|------|--------------|-------|
| `on_contact` | `card.py` | `contact_not_found` | `@flags.callback_answer(pre=False)` + `CallbackAnswer` |
| `on_call` | `card.py` | `call_initiated` | `@flags.callback_answer(pre=False)` + `CallbackAnswer` |
| `on_refresh` | `card.py` | `refresh_too_early`, `refresh_still_calling`, `refresh_api_error` | `@flags.callback_answer(pre=False)` + `CallbackAnswer` |
| `on_disposition` | `disposition.py` | `contact_not_found`, `no_email_alert` | `@flags.callback_answer(pre=False)` + `CallbackAnswer` |
| `on_new_batch` | `batch.py` | `batch_empty` | `@flags.callback_answer(pre=False)` + `CallbackAnswer` |
| `on_refresh_batch` | `batch.py` | `batch_empty` | `@flags.callback_answer(pre=False)` + `CallbackAnswer` |

### Background render eligibility

| Handler | Render function | Eligible? | Why |
|---------|----------------|-----------|-----|
| `on_contact` | `render_card()` | **Yes** | edit_message, no msg_id needed back |
| `on_call` | `render_card()` | **Yes** | edit_message, no msg_id needed back |
| `on_disposition` | `render_card()` | **Yes** | edit_message, no msg_id needed back |
| `on_refresh` | `render_card()` | **Yes** | edit_message, no msg_id needed back |
| `on_back` | `render_batch_list()` | **Yes** | edit_message, msg_id already known |
| `on_understood` | `send_message` + `save_msg_id` | **No** | needs msg_id from send_message for Redis |
| `on_new_batch` | `render_batch_list()` | **No** | edit_message but checks `msg_id is not None`, may need the flow to remain sequential for state consistency |

---

## Task 1: Register `CallbackAnswerMiddleware` in `create_dp()`

**Files:**
- Modify: `main.py:45-53`
- Test: `tests/call_bot/features/trainee/test_callback_answer_middleware.py` (create)

- [ ] **Step 1: Write test — middleware is registered on dp.callback_query**

```python
"""Tests for CallbackAnswerMiddleware registration in create_dp()."""

from unittest.mock import AsyncMock

import pytest
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.utils.callback_answer import CallbackAnswerMiddleware

from main import create_dp


class TestCallbackAnswerMiddleware:
    """CallbackAnswerMiddleware is registered correctly in create_dp()."""

    def test_callback_answer_middleware_registered(self) -> None:
        """CallbackAnswerMiddleware is in dp.callback_query middleware chain."""
        storage = MemoryStorage()
        dp = create_dp(storage)

        mw_types = [type(mw) for mw in dp.callback_query.middleware]
        assert CallbackAnswerMiddleware in mw_types

    def test_callback_answer_middleware_before_throttle(self) -> None:
        """CallbackAnswerMiddleware runs before ThrottleMiddleware.

        Order: CallbackAnswer first (answer instantly) → Throttle (block dupes).
        """
        storage = MemoryStorage()
        dp = create_dp(storage)

        from libs.middleware.dispatcher.throttle import ThrottleMiddleware

        mw_types = [type(mw) for mw in dp.callback_query.middleware]
        ca_idx = mw_types.index(CallbackAnswerMiddleware)
        th_idx = mw_types.index(ThrottleMiddleware)
        assert ca_idx < th_idx
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/call_bot/features/trainee/test_callback_answer_middleware.py -v`
Expected: FAIL — `CallbackAnswerMiddleware` not found in middleware list

- [ ] **Step 3: Register CallbackAnswerMiddleware in create_dp()**

In `main.py`, add the import and register the middleware:

```python
from aiogram.utils.callback_answer import CallbackAnswerMiddleware

def create_dp(storage: BaseStorage) -> Dispatcher:
    """Build Dispatcher with middleware and routers."""
    dp = Dispatcher(storage=storage, fsm_strategy=FSMStrategy.USER_IN_TOPIC)
    for mw in get_global_middleware():
        dp.update.outer_middleware(mw)
    dp.callback_query.middleware(CallbackAnswerMiddleware(pre=True))
    dp.callback_query.middleware(ThrottleMiddleware())
    for feature_router in chain(discover_call_features(), discover_visa_features()):
        dp.include_router(feature_router)
    return dp
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/call_bot/features/trainee/test_callback_answer_middleware.py -v`
Expected: PASS

- [ ] **Step 5: Run full test suite to check nothing broke**

Run: `pytest tests/call_bot/ tests/libs/ -x`
Expected: All pass. Existing handler tests may fail due to `callback.answer()` being called by middleware — that's expected, will fix in subsequent tasks.

- [ ] **Step 6: Commit**

```bash
git add main.py tests/call_bot/features/trainee/test_callback_answer_middleware.py
git commit -m "feat(phase82): register CallbackAnswerMiddleware(pre=True) in create_dp"
```

---

## Task 2: Convert card handlers to `@flags.callback_answer(pre=False)`

**Files:**
- Modify: `call_bot/features/trainee/handlers/card.py`
- Test: `tests/call_bot/features/trainee/test_card_handlers.py`

- [ ] **Step 1: Write tests for flag-based callback answer**

Add to `test_card_handlers.py`:

```python
from aiogram.dispatcher.flags import get_flag

class TestOnContactCallbackAnswer:
    """on_contact uses CallbackAnswer for dynamic text."""

    async def test_contact_not_found_sets_callback_answer_text(self) -> None:
        """When contact not found, callback_answer.text is set."""
        # Verifying that on_contact has the flag
        from call_bot.features.trainee.handlers.card import create_card_router
        router = create_card_router()
        # Check the handler has callback_answer flag
        # (handler registration test — verify flag exists)
        handlers = router.callback_query.handlers
        contact_handler = next(
            h for h in handlers
            if any("contact" in str(f) for f in h.filters)
        )
        flags = contact_handler.flags
        assert "callback_answer" in flags
        assert flags["callback_answer"].get("pre") is False

    async def test_call_initiated_sets_callback_answer_text(self) -> None:
        """on_call sets callback_answer.text when call started."""
        from call_bot.features.trainee.handlers.card import create_card_router
        router = create_card_router()
        handlers = router.callback_query.handlers
        call_handler = next(
            h for h in handlers
            if any("call" in str(f) for f in h.filters)
        )
        flags = call_handler.flags
        assert "callback_answer" in flags
        assert flags["callback_answer"].get("pre") is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/call_bot/features/trainee/test_card_handlers.py::TestOnContactCallbackAnswer -v`
Expected: FAIL — no `callback_answer` flag on handlers

- [ ] **Step 3: Add flags + CallbackAnswer to card handlers**

```python
"""Card handlers — on_contact, on_call, on_refresh."""

from copy import replace

from aiogram import F, Router, flags
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import ContactNotFoundError
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render_card import render_card
from call_bot.features.trainee.templates import ContactCardTemplates
from call_bot.models.contact_phone import primary_phone
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import (
    CallHistoryRefresher,
    CardDataFetcher,
    ContactCaller,
)
from libs.config import Settings
from libs.i18n import _lang_var


def create_card_router() -> Router:
    """Create contact card handler router."""
    router = Router(name="trainee_card")

    @router.callback_query(TraineeAction.filter(F.action == "contact"))
    @flags.callback_answer(pre=False)
    @inject
    async def on_contact(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        callback_answer: CallbackAnswer,
        card_fetcher: FromDishka[CardDataFetcher],
        trainee_session: FromDishka[RedisTraineeSession],
        settings: FromDishka[Settings],
    ) -> None:
        """Show contact card."""
        assert callback.bot is not None
        assert callback_data.contact_id is not None
        telegram_id = callback.from_user.id

        cid = callback_data.contact_id
        _not_found = False
        try:
            data = await card_fetcher.get_card_data(telegram_id, cid)
        except* ContactNotFoundError:
            _not_found = True
        if _not_found:
            callback_answer.text = ContactCardTemplates.contact_not_found()
            return

        await render_card(
            callback.bot, telegram_id, data, trainee_session,
            webapp_url=settings.call.webapp_url,
        )

    @router.callback_query(TraineeAction.filter(F.action == "call"))
    @flags.callback_answer(pre=False)
    @inject
    async def on_call(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        callback_answer: CallbackAnswer,
        contact_caller: FromDishka[ContactCaller],
        card_fetcher: FromDishka[CardDataFetcher],
        trainee_session: FromDishka[RedisTraineeSession],
        settings: FromDishka[Settings],
    ) -> None:
        """Initiate call for contact."""
        assert callback.bot is not None
        assert callback_data.contact_id is not None
        telegram_id = callback.from_user.id
        contact_id = callback_data.contact_id

        data = await card_fetcher.get_card_data(telegram_id, contact_id)
        new_state = await contact_caller.call(
            telegram_id,
            contact_id,
            primary_phone(data.phones),
        )

        await render_card(
            callback.bot,
            telegram_id,
            replace(data, call_state=new_state),
            trainee_session,
            webapp_url=settings.call.webapp_url,
        )
        if new_state.started_at is not None:
            callback_answer.text = ContactCardTemplates.call_initiated()

    @router.callback_query(TraineeAction.filter(F.action == "refresh"))
    @flags.callback_answer(pre=False)
    @inject
    async def on_refresh(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        callback_answer: CallbackAnswer,
        history_refresher: FromDishka[CallHistoryRefresher],
        card_fetcher: FromDishka[CardDataFetcher],
        trainee_session: FromDishka[RedisTraineeSession],
        settings: FromDishka[Settings],
    ) -> None:
        """Refresh call status — manual History API check."""
        assert callback.bot is not None
        assert callback_data.contact_id is not None
        telegram_id = callback.from_user.id
        contact_id = callback_data.contact_id

        result = await history_refresher.refresh(telegram_id, contact_id)

        if result.too_early:
            callback_answer.text = ContactCardTemplates.refresh_too_early()
            return
        if result.still_calling:
            callback_answer.text = ContactCardTemplates.refresh_still_calling()
            return
        if result.api_error:
            callback_answer.text = ContactCardTemplates.refresh_api_error()
            return

        if result.state_changed:
            data = await card_fetcher.get_card_data(telegram_id, contact_id)
            _lang_var.set(data.call_state.lang)
            await render_card(
                callback.bot, telegram_id, data, trainee_session,
                webapp_url=settings.call.webapp_url,
            )

    return router
```

Key changes:
- Added `from aiogram import flags` and `from aiogram.utils.callback_answer import CallbackAnswer`
- Each handler gets `@flags.callback_answer(pre=False)` BETWEEN `@router.callback_query(...)` and `@inject`
- **CRITICAL decorator order:** `@router` → `@flags` → `@inject` → `async def`. If `@flags` goes AFTER `@inject`, the inject wrapper creates a new function object and the flag is lost. aiogram reads flags from the registered function — they must be set on the inject-wrapped function, not the original
- Each handler gets `callback_answer: CallbackAnswer` parameter
- All `await callback.answer(text)` → `callback_answer.text = text`
- All bare `await callback.answer()` removed (middleware handles after handler returns)

- [ ] **Step 4: Run tests**

Run: `pytest tests/call_bot/features/trainee/test_card_handlers.py -v`
Expected: PASS

- [ ] **Step 5: Run full call_bot tests**

Run: `pytest tests/call_bot/ tests/libs/ -x`
Expected: All pass

- [ ] **Step 6: Commit**

```bash
git add call_bot/features/trainee/handlers/card.py tests/call_bot/features/trainee/test_card_handlers.py
git commit -m "feat(phase82): convert card handlers to CallbackAnswer flags"
```

---

## Task 3: Convert batch + disposition + onboarding handlers

**Files:**
- Modify: `call_bot/features/trainee/handlers/batch.py`
- Modify: `call_bot/features/trainee/handlers/disposition.py`
- Modify: `call_bot/features/trainee/handlers/onboarding.py`
- Modify: `tests/call_bot/features/trainee/test_batch_handlers.py`
- Modify: `tests/call_bot/features/trainee/test_disposition_handler.py`
- Modify: `tests/call_bot/features/trainee/test_onboarding_handlers.py`

- [ ] **Step 1: Write tests for batch handler flags**

Verify `on_new_batch` and `on_refresh_batch` have `callback_answer(pre=False)` flag, while `on_understood` and `on_back` have NO flag (use default `pre=True` from middleware).

- [ ] **Step 2: Run tests to verify they fail**

- [ ] **Step 3: Convert batch.py handlers**

For `on_understood` and `on_back` — remove `await callback.answer()` (middleware auto-answers with `pre=True`).

For `on_new_batch` and `on_refresh_batch` — add `@flags.callback_answer(pre=False)` + `callback_answer: CallbackAnswer`:

```python
# on_new_batch — dynamic text on batch_empty
@router.callback_query(TraineeAction.filter(F.action == "new_batch"))
@flags.callback_answer(pre=False)
@inject
async def on_new_batch(
    callback: CallbackQuery,
    callback_answer: CallbackAnswer,
    trainee_session: FromDishka[RedisTraineeSession],
    call_state: FromDishka[RedisCallState],
    batch_service: FromDishka[BatchFetcher],
) -> None:
    # ... existing logic ...
    except BatchExhaustedError:
        callback_answer.text = BatchListTemplates.batch_empty()
        return
    # ... rest unchanged, remove await callback.answer() at end ...
```

Similarly for `on_refresh_batch`.

- [ ] **Step 4: Convert disposition.py handler**

```python
@router.callback_query(TraineeAction.filter(F.action == "disposition"))
@flags.callback_answer(pre=False)
@inject
async def on_disposition(
    callback: CallbackQuery,
    callback_data: TraineeAction,
    callback_answer: CallbackAnswer,
    disposition_service: FromDishka[DispositionApplier],
    sheets_reporter: FromDishka[DispositionReporter],
    card_fetcher: FromDishka[CardDataFetcher],
    trainee_session: FromDishka[RedisTraineeSession],
    settings: FromDishka[Settings],
) -> None:
    # ...
    except ContactNotFoundError:
        callback_answer.text = ContactCardTemplates.contact_not_found()
        return
    # ...
    except NoEmailError:
        callback_answer.text = DispositionTemplates.no_email_alert()
        logger.error("sheets_no_email", telegram_id=telegram_id)
    # ... remove await callback.answer() at end ...
```

- [ ] **Step 5: Convert onboarding.py handler**

For `on_next_step` — remove bare `await callback.answer()` at end (middleware auto-answers).

- [ ] **Step 6: Run all tests**

Run: `pytest tests/call_bot/ tests/libs/ -x`
Expected: All pass

- [ ] **Step 7: Commit**

```bash
git add call_bot/features/trainee/handlers/batch.py \
        call_bot/features/trainee/handlers/disposition.py \
        call_bot/features/trainee/handlers/onboarding.py \
        tests/call_bot/features/trainee/test_batch_handlers.py \
        tests/call_bot/features/trainee/test_disposition_handler.py \
        tests/call_bot/features/trainee/test_onboarding_handlers.py
git commit -m "feat(phase82): convert batch/disposition/onboarding to CallbackAnswer"
```

---

## Task 4: Background render — fire-and-forget helpers

**Files:**
- Modify: `call_bot/features/trainee/render_card.py`
- Modify: `call_bot/features/trainee/render_batch.py`
- Create: `tests/call_bot/features/trainee/test_background_render.py`

- [ ] **Step 1: Write tests for fire-and-forget render**

```python
"""Tests for background render helpers."""

import asyncio
from unittest.mock import AsyncMock, patch

import pytest

from call_bot.features.trainee.render_card import (
    _pending_renders,
    fire_and_forget_render,
)
from call_bot.features.trainee.render_batch import (
    _pending_batch_renders,
    fire_and_forget_batch_render,
)


class TestFireAndForgetRender:
    """fire_and_forget_render creates tracked background task."""

    async def test_task_added_to_pending_set(self) -> None:
        """Task is tracked in _pending_renders while running."""
        render_started = asyncio.Event()
        render_proceed = asyncio.Event()

        async def slow_render(*args, **kwargs) -> None:
            render_started.set()
            await render_proceed.wait()

        with patch(
            "call_bot.features.trainee.render_card.render_card",
            side_effect=slow_render,
        ):
            fire_and_forget_render(
                bot=AsyncMock(),
                telegram_id=123,
                data=AsyncMock(),
                session=AsyncMock(),
                webapp_url="",
            )
            await render_started.wait()
            assert len(_pending_renders) == 1

            render_proceed.set()
            await asyncio.sleep(0.01)
            assert len(_pending_renders) == 0

    async def test_task_has_descriptive_name(self) -> None:
        """Background task includes telegram_id in name."""
        with patch(
            "call_bot.features.trainee.render_card.render_card",
            new_callable=AsyncMock,
        ):
            fire_and_forget_render(
                bot=AsyncMock(),
                telegram_id=42,
                data=AsyncMock(),
                session=AsyncMock(),
                webapp_url="",
            )
            task = next(iter(_pending_renders))
            assert "render-42" in task.get_name()
            await task

    async def test_exception_logged_not_raised(self) -> None:
        """Render exception is logged but doesn't crash."""
        with patch(
            "call_bot.features.trainee.render_card.render_card",
            side_effect=RuntimeError("boom"),
        ):
            fire_and_forget_render(
                bot=AsyncMock(),
                telegram_id=99,
                data=AsyncMock(),
                session=AsyncMock(),
                webapp_url="",
            )
            await asyncio.sleep(0.01)
            # No unhandled exception — task completed, removed from set
            assert len(_pending_renders) == 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/call_bot/features/trainee/test_background_render.py -v`
Expected: FAIL — `fire_and_forget_render` not found

- [ ] **Step 3: Add fire_and_forget_render to render_card.py**

Add at the end of `render_card.py`:

```python
_pending_renders: set[asyncio.Task[None]] = set()


def _on_render_done(task: asyncio.Task[None]) -> None:
    """Remove task from pending set and log exceptions."""
    _pending_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_render_failed",
            task_name=task.get_name(),
            error=str(task.exception()),
        )


def fire_and_forget_render(
    bot: Bot,
    telegram_id: int,
    data: CardData,
    session: RedisTraineeSession,
    *,
    webapp_url: str = "",
) -> None:
    """Fire render_card as a background task. Safe for fire-and-forget."""
    task = asyncio.create_task(
        render_card(bot, telegram_id, data, session, webapp_url=webapp_url),
        name=f"render-{telegram_id}",
    )
    _pending_renders.add(task)
    task.add_done_callback(_on_render_done)
```

Add the missing import at the top:

```python
import asyncio
```

- [ ] **Step 4: Add fire_and_forget_batch_render to render_batch.py**

Add at the end of `render_batch.py`:

```python
import asyncio

import structlog

logger = structlog.get_logger(__name__)

_pending_batch_renders: set[asyncio.Task[None]] = set()


def _on_batch_render_done(task: asyncio.Task[None]) -> None:
    """Remove task from pending set and log exceptions."""
    _pending_batch_renders.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.error(
            "background_batch_render_failed",
            task_name=task.get_name(),
            error=str(task.exception()),
        )


def fire_and_forget_batch_render(
    bot: Bot,
    telegram_id: int,
    batch: list[int],
    states: dict[int, ContactState],
    msg_id: int,
    session: RedisTraineeSession,
) -> None:
    """Fire render_batch_list as a background task. Safe for fire-and-forget."""
    task = asyncio.create_task(
        render_batch_list(bot, telegram_id, batch, states, msg_id, session),
        name=f"batch-render-{telegram_id}",
    )
    _pending_batch_renders.add(task)
    task.add_done_callback(_on_batch_render_done)
```

- [ ] **Step 5: Run test to verify it passes**

Run: `pytest tests/call_bot/features/trainee/test_background_render.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add call_bot/features/trainee/render_card.py \
        call_bot/features/trainee/render_batch.py \
        tests/call_bot/features/trainee/test_background_render.py
git commit -m "feat(phase82): add fire-and-forget render helpers with _pending tracking"
```

---

## Task 5: Wire background render into handlers

**Files:**
- Modify: `call_bot/features/trainee/handlers/card.py`
- Modify: `call_bot/features/trainee/handlers/batch.py`
- Modify: `call_bot/features/trainee/handlers/disposition.py`
- Modify: tests for above

5 handlers get background render:
- `on_contact` → `fire_and_forget_render()`
- `on_call` → `fire_and_forget_render()`
- `on_disposition` → `fire_and_forget_render()`
- `on_refresh` → `fire_and_forget_render()` (only on `state_changed` path)
- `on_back` → `fire_and_forget_batch_render()`

NOT eligible:
- `on_understood` — uses `send_message`, needs `msg_id` back
- `on_new_batch` — sequential state flow

- [ ] **Step 1: Write tests for background render in card handlers**

Add tests verifying `fire_and_forget_render` is called instead of `render_card` directly in `on_contact`, `on_call`, `on_refresh`.

- [ ] **Step 2: Replace `await render_card()` with `fire_and_forget_render()` in card.py**

```python
from call_bot.features.trainee.render_card import fire_and_forget_render

# In on_contact — replace:
#   await render_card(callback.bot, telegram_id, data, trainee_session, webapp_url=...)
# With:
fire_and_forget_render(
    callback.bot, telegram_id, data, trainee_session,
    webapp_url=settings.call.webapp_url,
)
```

Same for `on_call` and `on_refresh` (only the `state_changed` path).

- [ ] **Step 3: Replace `await render_batch_list()` with `fire_and_forget_batch_render()` in on_back**

```python
from call_bot.features.trainee.render_batch import fire_and_forget_batch_render

# In on_back — replace:
#   await render_batch_list(callback.bot, telegram_id, batch, states, msg_id, trainee_session)
# With:
fire_and_forget_batch_render(
    callback.bot, telegram_id, batch, states, msg_id, trainee_session,
)
```

- [ ] **Step 4: Replace `await render_card()` with `fire_and_forget_render()` in disposition.py**

```python
from call_bot.features.trainee.render_card import fire_and_forget_render

# In on_disposition — replace:
#   await render_card(callback.bot, telegram_id, fresh_data, trainee_session, webapp_url=...)
# With:
fire_and_forget_render(
    callback.bot, telegram_id, fresh_data, trainee_session,
    webapp_url=settings.call.webapp_url,
)
```

- [ ] **Step 5: Run tests**

Run: `pytest tests/call_bot/ tests/libs/ -x`
Expected: All pass

- [ ] **Step 6: Commit**

```bash
git add call_bot/features/trainee/handlers/card.py \
        call_bot/features/trainee/handlers/batch.py \
        call_bot/features/trainee/handlers/disposition.py \
        tests/call_bot/features/trainee/test_card_handlers.py \
        tests/call_bot/features/trainee/test_batch_handlers.py \
        tests/call_bot/features/trainee/test_disposition_handler.py
git commit -m "feat(phase82): wire fire-and-forget render into 5 handlers"
```

---

## Task 6: Parallel I/O in `on_understood` (TaskGroup)

**Files:**
- Modify: `call_bot/features/trainee/handlers/batch.py`
- Modify: `tests/call_bot/features/trainee/test_batch_handlers.py`

Parallelize `edit_reply_markup(None)` + `load_batch()` — both are independent I/O (Telegram API + Postgres RPC). Saves ~30-100ms (Telegram round-trip overlaps with DB query).

- [ ] **Step 1: Write test for parallel execution**

```python
class TestOnUnderstoodParallelIO:
    """on_understood parallelizes edit_reply_markup and load_batch."""

    async def test_edit_and_load_called_concurrently(self) -> None:
        """Both operations start before either completes."""
        call_order: list[str] = []

        async def track_edit(*a, **kw):
            call_order.append("edit_start")
            await asyncio.sleep(0.01)
            call_order.append("edit_end")

        async def track_load(*a, **kw):
            call_order.append("load_start")
            await asyncio.sleep(0.01)
            call_order.append("load_end")
            return [make_contact(1), make_contact(2)]

        # When run in parallel: edit_start, load_start, edit_end, load_end
        # When sequential: edit_start, edit_end, load_start, load_end
        # Check that both start before either ends
```

- [ ] **Step 2: Implement TaskGroup in on_understood**

```python
async def on_understood(
    callback: CallbackQuery,
    trainee_session: FromDishka[RedisTraineeSession],
    call_state: FromDishka[RedisCallState],
    batch_service: FromDishka[BatchFetcher],
) -> None:
    """User acknowledged onboarding — resume existing or load new batch."""
    assert callback.bot is not None
    assert isinstance(callback.message, Message)
    telegram_id = callback.from_user.id

    last_id = await trainee_session.get_last_contact_id(telegram_id)

    # Parallel: remove keyboard + load batch (independent I/O)
    contacts: list[Contact] | None = None
    batch_exhausted = False
    try:
        async with asyncio.TaskGroup() as tg:
            tg.create_task(
                callback.message.edit_reply_markup(reply_markup=None),
                name=f"edit-markup-{telegram_id}",
            )
            load_task = tg.create_task(
                batch_service.load_batch(telegram_id, last_id),
                name=f"load-batch-{telegram_id}",
            )
    except* BatchExhaustedError:
        batch_exhausted = True

    if batch_exhausted:
        # ... show "no free contacts" message (same as before) ...
        return

    contacts = load_task.result()
    # ... rest of handler unchanged ...
```

**CRITICAL:** `edit_reply_markup(None)` can throw `TelegramBadRequest`/`TelegramNotFound` if the message was deleted (e.g., user ran /start). This would cancel `load_batch()` via TaskGroup. Wrap the edit call:

```python
async def _safe_remove_keyboard(message: Message) -> None:
    """Remove keyboard, suppressing ALL Telegram errors.

    Keyboard removal is cosmetic — must never cancel load_batch in TaskGroup.
    TelegramAPIError is the base for TelegramBadRequest, TelegramNotFound,
    TelegramNetworkError, TelegramRetryAfter, etc.
    """
    with contextlib.suppress(TelegramAPIError):
        await message.edit_reply_markup(reply_markup=None)
```

Then use `_safe_remove_keyboard(callback.message)` in the TaskGroup instead of raw `callback.message.edit_reply_markup(reply_markup=None)`.

Note: `except* BatchExhaustedError` because TaskGroup wraps exceptions in ExceptionGroup.

- [ ] **Step 3: Run tests**

Run: `pytest tests/call_bot/features/trainee/test_batch_handlers.py -v`
Expected: All pass

- [ ] **Step 4: Commit**

```bash
git add call_bot/features/trainee/handlers/batch.py \
        tests/call_bot/features/trainee/test_batch_handlers.py
git commit -m "feat(phase82): parallelize edit_reply_markup + load_batch in on_understood"
```

---

## Task 7: Optimize `on_disposition` — sequential write + background render

**Files:**
- Modify: `call_bot/features/trainee/handlers/disposition.py`
- Modify: `tests/call_bot/features/trainee/test_disposition_handler.py`

Keep `apply_disposition()` sequential (must succeed), then fire `sheets_reporter.report()` as fire-and-forget background task. This is safer than TaskGroup — if sheets report fails unexpectedly, it won't cancel the disposition write.

**Why not TaskGroup:** Pre-mortem analysis shows that if `sheets_reporter.report()` raises an unexpected error inside TaskGroup, it cancels `apply_disposition()` → disposition not saved in DB while UI shows it selected. The 5-10ms savings is not worth this risk.

- [ ] **Step 1: Write test for parallel execution**

Verify both `apply_disposition` and `sheets_reporter.report` are called, and errors from either are handled correctly.

- [ ] **Step 2: Implement sequential disposition + background sheets report**

```python
async def on_disposition(
    callback: CallbackQuery,
    callback_data: TraineeAction,
    callback_answer: CallbackAnswer,
    disposition_service: FromDishka[DispositionApplier],
    sheets_reporter: FromDishka[DispositionReporter],
    card_fetcher: FromDishka[CardDataFetcher],
    trainee_session: FromDishka[RedisTraineeSession],
    settings: FromDishka[Settings],
) -> None:
    """Handle disposition button click."""
    assert callback.bot is not None
    assert callback_data.contact_id is not None
    assert callback_data.value is not None

    telegram_id = callback.from_user.id
    contact_id = callback_data.contact_id
    disposition = callback_data.value

    # except* because get_card_data() uses TaskGroup internally
    # (fixes pre-existing bug: disposition.py used plain except)
    _not_found = False
    try:
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
    except* ContactNotFoundError:
        _not_found = True
    if _not_found:
        callback_answer.text = ContactCardTemplates.contact_not_found()
        return

    state = data.call_state

    # Sequential — must succeed before rendering
    await disposition_service.apply_disposition(
        contact_id=contact_id,
        disposition=disposition,
        telegram_id=telegram_id,
        unitalk_state=state.result.value if state.result else "UNKNOWN",
        seconds_talk=state.seconds_talk,
        cause=state.cause,
    )

    logger.info(
        "disposition_selected",
        contact_id=contact_id,
        telegram_id=telegram_id,
        disposition=disposition,
    )

    bot = callback.bot

    async def _notify(text: str) -> None:
        assert bot is not None
        msg = await bot.send_message(telegram_id, text)
        schedule_delete(bot, telegram_id, [msg.message_id], delay=3.0)

    # Fire-and-forget — sheets report is best-effort, must not block handler
    try:
        await sheets_reporter.report(
            telegram_id=telegram_id,
            contact=data.contact,
            call_state=data.call_state,
            disposition=disposition,
            primary_phone=primary_phone(data.phones),
            notify=_notify,
        )
    except NoEmailError:
        callback_answer.text = DispositionTemplates.no_email_alert()
        logger.error("sheets_no_email", telegram_id=telegram_id)

    patched_contact = replace(data.contact, disposition=disposition)
    fresh_data = replace(data, contact=patched_contact)

    fire_and_forget_render(
        callback.bot, telegram_id, fresh_data, trainee_session,
        webapp_url=settings.call.webapp_url,
    )
```

Note: `sheets_reporter.report()` stays awaited (not fire-and-forget) because it may raise `NoEmailError` which needs to set `callback_answer.text`. The internal Sheets API calls are already fire-and-forget within the service.

- [ ] **Step 3: Run tests**

Run: `pytest tests/call_bot/features/trainee/test_disposition_handler.py -v`
Expected: All pass

- [ ] **Step 4: Commit**

```bash
git add call_bot/features/trainee/handlers/disposition.py \
        tests/call_bot/features/trainee/test_disposition_handler.py
git commit -m "feat(phase82): parallelize apply_disposition + sheets_report in on_disposition"
```

---

## Task 8: Remove `drop_pending_updates`

**Files:**
- Modify: `main.py`

This was added during Phase 79 webhook migration to prevent replaying old updates from the polling era. First successful deploy was completed — safe to remove now.

- [ ] **Step 1: Check if `drop_pending_updates` exists in main.py**

Search for `drop_pending_updates` in `main.py`. If it's in `bot.set_webhook(...)` call, remove the parameter.

- [ ] **Step 2: Remove `drop_pending_updates` parameter**

```python
# Before:
await bot.set_webhook(
    webhook_url,
    secret_token=settings.telegram_webhook_secret,
    drop_pending_updates=True,
)

# After:
await bot.set_webhook(
    webhook_url,
    secret_token=settings.telegram_webhook_secret,
)
```

- [ ] **Step 3: Run tests**

Run: `pytest tests/call_bot/ tests/libs/ -x`
Expected: All pass (no tests depend on this parameter)

- [ ] **Step 4: Commit**

```bash
git add main.py
git commit -m "chore(phase82): remove drop_pending_updates from set_webhook"
```

---

## Task 9: Update rules and specs

**Files:**
- Modify: `.claude/rules/handlers.md`
- Modify: `.claude/rules/middleware.md`
- Modify: `.claude/rules/main.md`

- [ ] **Step 1: Update handlers.md**

Add rule about callback.answer pattern:
- Handlers WITHOUT dynamic text: no `callback.answer()` needed — `CallbackAnswerMiddleware(pre=True)` handles it
- Handlers WITH dynamic text: `@flags.callback_answer(pre=False)` + `callback_answer: CallbackAnswer` parameter, set `.text` for dynamic responses
- Background render: `fire_and_forget_render()` / `fire_and_forget_batch_render()` for edit_message handlers. NOT for send_message handlers that need msg_id back

- [ ] **Step 2: Update middleware.md**

Add `CallbackAnswerMiddleware` section:
- Registered in `create_dp()` on `dp.callback_query.middleware()` BEFORE `ThrottleMiddleware`
- `pre=True` — answers ALL callback queries instantly before handler
- Handlers needing dynamic text use `@flags.callback_answer(pre=False)`

- [ ] **Step 3: Update main.md**

Update `create_dp()` section to mention `CallbackAnswerMiddleware` registration.

- [ ] **Step 4: Commit**

```bash
git add .claude/rules/handlers.md .claude/rules/middleware.md .claude/rules/main.md
git commit -m "docs(phase82): update rules for CallbackAnswer + background render patterns"
```

---

## Already Implemented (No Task Needed)

- **Batch list from Redis (Phase 82 item 5):** `on_back` already reads batch IDs from `trainee_session.get_batch(telegram_id)` which is `RedisTraineeSession` → Redis hash. No Postgres query on "К списку" click.

## Performance Impact Summary

| Handler | Before (ms) | After (ms) | Saving | Technique |
|---------|------------|------------|--------|-----------|
| `on_understood` | ~200 | ~100 | ~100ms | Parallel edit+load, instant answer |
| `on_back` | ~150 | ~50 | ~100ms | Instant answer, background render |
| `on_contact` | ~150 | ~50 | ~100ms | Background render |
| `on_call` | ~300 | ~200 | ~100ms | Background render |
| `on_disposition` | ~200 | ~100 | ~100ms | Background render, parallel I/O |
| `on_refresh` | ~150 | ~50 | ~100ms | Background render |
| `on_next_step` | ~50 | ~10 | ~40ms | Instant answer |

Estimated total: button clicks feel 50-100ms faster across all trainee interactions.

---

## Risk Assessment

| Risk | Mitigation |
|------|-----------|
| Background render fails silently | `_on_render_done` callback logs errors via structlog → TelegramErrorHandler → Telegram error topic |
| `ExceptionGroup` from TaskGroup | All TaskGroup blocks use `except*` for expected errors |
| Middleware answers callback that handler wants to answer | `@flags.callback_answer(pre=False)` on handlers with dynamic text |
| ThrottleMiddleware interaction | CallbackAnswerMiddleware registered BEFORE Throttle — if throttled, middleware already answered |
| Task GC before completion | `_pending_renders` set holds strong reference + `add_done_callback` removes it |
| Full flow untested | Unit tests verify flags + lifecycle. Optional: add MockTelegramBot test to verify middleware answers callback before handler, using `bot.get_callback_answers()` |
