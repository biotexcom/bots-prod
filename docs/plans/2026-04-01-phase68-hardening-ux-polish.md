# Phase 68: Hardening + UX Polish — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Protect all buttons from double-click, make spreadsheet creation non-blocking, harden startup against crashes, add missing tests, fix msg 3 overwrite bug.

**Architecture:** ThrottleMiddleware on dispatcher level protects all callback buttons globally (in-memory TTLCache, no Redis). Spreadsheet creation moves to fire-and-forget with asyncio.Lock for race protection. provide_menu wraps in try/except. Batch always sends new message instead of editing msg 3.

**Tech Stack:** aiogram 3.x, cachetools.TTLCache, asyncio.Lock, pytest

---

## File Map

| File | Action | Responsibility |
|------|--------|----------------|
| `libs/middleware/dispatcher/throttle.py` | Create | ThrottleMiddleware — in-memory 1s debounce for all callback_query |
| `libs/middleware/__init__.py` | Modify | Export ThrottleMiddleware, add to `get_global_middleware` return |
| `main.py` | Modify | Register ThrottleMiddleware on `dp.callback_query` (not update) |
| `call_bot/services/sheets_report_service.py` | Modify | Move spreadsheet creation to fire-and-forget with Lock |
| `libs/common/provide_menu.py` | Modify | Wrap startup handler in try/except |
| `libs/bot_info.py` | No change | Already implemented get+compare |
| `call_bot/features/trainee/handlers/batch.py` | Modify | on_understood always sends new message for batch |
| `tests/libs/middleware/test_throttle.py` | Create | ThrottleMiddleware unit tests |
| `tests/libs/common/test_bot_info.py` | Create | setup_bot_info get+compare tests |
| `tests/libs/common/test_provide_menu_resilience.py` | Create | provide_menu crash resilience test |

---

### Task 1: ThrottleMiddleware — global callback debounce

**Files:**
- Create: `libs/middleware/dispatcher/throttle.py`
- Modify: `libs/middleware/__init__.py`
- Modify: `main.py`
- Create: `tests/libs/middleware/test_throttle.py`

- [ ] **Step 1: Write failing tests**

```python
"""Tests for ThrottleMiddleware — callback_query double-click protection."""

import time
from unittest.mock import AsyncMock

from call_bot.features.trainee.callbacks import TraineeAction


class TestThrottleMiddleware:
    """In-memory throttle blocks duplicate callback_query within TTL."""

    async def test_first_click_passes_through(self) -> None:
        from libs.middleware.dispatcher.throttle import ThrottleMiddleware

        mw = ThrottleMiddleware(ttl=1.0)
        handler = AsyncMock(return_value=None)
        event = AsyncMock()
        event.from_user.id = 100
        event.data = "trainee:call:42"
        event.answer = AsyncMock()

        await mw(handler, event, {})

        handler.assert_awaited_once()
        event.answer.assert_not_awaited()

    async def test_second_click_within_ttl_blocked(self) -> None:
        from libs.middleware.dispatcher.throttle import ThrottleMiddleware

        mw = ThrottleMiddleware(ttl=1.0)
        handler = AsyncMock(return_value=None)
        event = AsyncMock()
        event.from_user.id = 100
        event.data = "trainee:call:42"
        event.answer = AsyncMock()

        await mw(handler, event, {})
        handler.reset_mock()
        event.answer.reset_mock()

        await mw(handler, event, {})

        handler.assert_not_awaited()
        event.answer.assert_awaited_once()

    async def test_different_buttons_not_blocked(self) -> None:
        from libs.middleware.dispatcher.throttle import ThrottleMiddleware

        mw = ThrottleMiddleware(ttl=1.0)
        handler = AsyncMock(return_value=None)

        event1 = AsyncMock()
        event1.from_user.id = 100
        event1.data = "trainee:call:42"
        event1.answer = AsyncMock()

        event2 = AsyncMock()
        event2.from_user.id = 100
        event2.data = "trainee:contact:42"
        event2.answer = AsyncMock()

        await mw(handler, event1, {})
        await mw(handler, event2, {})

        assert handler.await_count == 2

    async def test_different_users_not_blocked(self) -> None:
        from libs.middleware.dispatcher.throttle import ThrottleMiddleware

        mw = ThrottleMiddleware(ttl=1.0)
        handler = AsyncMock(return_value=None)

        event1 = AsyncMock()
        event1.from_user.id = 100
        event1.data = "trainee:call:42"
        event1.answer = AsyncMock()

        event2 = AsyncMock()
        event2.from_user.id = 200
        event2.data = "trainee:call:42"
        event2.answer = AsyncMock()

        await mw(handler, event1, {})
        await mw(handler, event2, {})

        assert handler.await_count == 2
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/libs/middleware/test_throttle.py -v`
Expected: FAIL — module not found

- [ ] **Step 3: Implement ThrottleMiddleware**

Create `libs/middleware/dispatcher/throttle.py`:

```python
"""ThrottleMiddleware — in-memory callback_query debounce."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from aiogram import BaseMiddleware
from cachetools import TTLCache

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aiogram.types import CallbackQuery


class ThrottleMiddleware(BaseMiddleware):
    """Block duplicate callback_query from same user+data within TTL.

    Uses in-memory TTLCache — no Redis, no I/O, ~50ns per check.
    Entries auto-expire after TTL seconds.
    """

    __slots__ = ("_cache",)

    def __init__(self, ttl: float = 1.0) -> None:
        self._cache: TTLCache[tuple[int, str], bool] = TTLCache(
            maxsize=10_000, ttl=ttl,
        )

    async def __call__(
        self,
        handler: Callable[[CallbackQuery, dict[str, Any]], Awaitable[Any]],
        event: CallbackQuery,
        data: dict[str, Any],
    ) -> Any:
        key = (event.from_user.id, event.data or "")
        if key in self._cache:
            await event.answer()
            return None
        self._cache[key] = True
        return await handler(event, data)
```

- [ ] **Step 4: Register in main.py**

In `main.py`, add after existing global middleware registration:

```python
from libs.middleware.dispatcher.throttle import ThrottleMiddleware

# In create_dp(), after the for loop:
dp.callback_query.middleware(ThrottleMiddleware())
```

Update `libs/middleware/__init__.py` — add to exports:

```python
from libs.middleware.dispatcher.throttle import ThrottleMiddleware

# Add to __all__:
"ThrottleMiddleware",
```

- [ ] **Step 5: Run tests**

Run: `pytest tests/libs/middleware/test_throttle.py -v`
Expected: 4 PASS

- [ ] **Step 6: Run full test suite**

Run: `pytest tests/ -x`
Expected: All pass

- [ ] **Step 7: Commit**

```
git add libs/middleware/dispatcher/throttle.py libs/middleware/__init__.py main.py tests/libs/middleware/test_throttle.py
git commit -m "feat: ThrottleMiddleware — global callback debounce (1s TTL, in-memory)

Co-Authored-By: Claude Opus 4.6 (1M context) <noreply@anthropic.com>"
```

---

### Task 2: Background spreadsheet creation

**Files:**
- Modify: `call_bot/services/sheets_report_service.py`

- [ ] **Step 1: Add asyncio.Lock and move creation to fire-and-forget**

The spreadsheet creation block (lines 89-108) currently blocks the handler for ~11 sec. Move it to a background task with a per-manager Lock to prevent double creation.

Replace the `if not sid:` block in `report()`:

```python
# Module-level lock dict for per-manager spreadsheet creation
_creation_locks: dict[int, asyncio.Lock] = {}


class SheetsReportService:
    # ... existing __init__ ...

    async def report(self, ...) -> None:
        # ... existing code until sid = manager.spreadsheet_id ...

        if not sid:
            # Fire-and-forget: create spreadsheet + append row
            # Capture all needed data before REQUEST scope closes
            manager_id = manager.id
            manager_name = manager.name
            email = manager.email
            owner_email = self._settings.sheets_manager_email
            folder_id = self._settings.sheets_folder_id
            sheets = self._sheets
            writer = self._manager_writer

            async def _create_and_append() -> None:
                lock = _creation_locks.setdefault(manager_id, asyncio.Lock())
                async with lock:
                    # Re-check: another task may have created it
                    mgr = await self._manager_reader.get_by_telegram_id(telegram_id)
                    if mgr and mgr.spreadsheet_id:
                        await sheets.append_row(mgr.spreadsheet_id, row)
                        return
                    try:
                        new_sid = await sheets.create_spreadsheet(
                            spreadsheet_title(manager_name),
                            folder_id=folder_id,
                        )
                        await sheets.share(new_sid, email, "reader")
                        if owner_email:
                            await sheets.share(new_sid, owner_email, "reader")
                        await sheets.setup_header(new_sid, headers())
                        await writer.update_spreadsheet_id(manager_id, new_sid)
                        await sheets.append_row(new_sid, row)
                        logger.info(
                            "sheets_created_for_manager",
                            manager_id=manager_id,
                            spreadsheet_id=new_sid,
                        )
                    except _SHEETS_RETRY_ON:
                        logger.exception("sheets_create_failed", manager_id=manager_id)

            task = asyncio.create_task(
                _create_and_append(),
                name=f"sheets-create-{manager.id}",
            )
            _pending.add(task)
            task.add_done_callback(_pending.discard)
            return

        # Existing fire-and-forget append
        task = asyncio.create_task(
            self._sheets.append_row(sid, row),
            name=f"sheets-{contact.id}",
        )
        _pending.add(task)
        task.add_done_callback(_pending.discard)
```

**Important:** `_create_and_append` uses `self._manager_reader` which is REQUEST-scoped. This won't work after request ends. Need to pass `ManagerAuthChecker` to the closure. But `ManagerAuthChecker` reads from Supabase which is APP-scoped. Check if `get_by_telegram_id` works after request scope closes.

Actually, looking at the provider: `ContactProvider` has APP-scoped `ContactByIdReader`. Similarly, we need an APP-scoped reader here. For now, keep it simpler — just use the `manager_writer` which is REQUEST-scoped but the actual Supabase client is APP-scoped.

**Simpler approach:** Don't re-check in background. The Lock ensures only one creation per manager. If two dispositions come simultaneously, the second will wait for the Lock, then find spreadsheet_id already set.

Wait — the Lock approach has a problem: `self._manager_reader` is REQUEST-scoped. After handler returns, Dishka closes the request scope. The background task will fail.

**Safest approach:** Keep spreadsheet creation as `await` (blocking) but move ONLY `share()` + `setup_header()` to background (they're the slow parts). `create_spreadsheet()` + `update_spreadsheet_id()` stay synchronous (~2-3 sec instead of 11).

Actually, the simplest fix: just accept ~3 sec for first disposition (create spreadsheet), and make share+header setup background:

```python
if not sid:
    try:
        sid = await self._sheets.create_spreadsheet(
            spreadsheet_title(manager.name),
            folder_id=self._settings.sheets_folder_id,
        )
        await self._manager_writer.update_spreadsheet_id(manager.id, sid)
        logger.info(
            "sheets_created_for_manager",
            manager_id=manager.id,
            spreadsheet_id=sid,
        )
        # Background: share + header (slow, ~8 sec)
        async def _setup_sheets() -> None:
            try:
                await self._sheets.share(sid, manager.email, "reader")
                owner_email = self._settings.sheets_manager_email
                if owner_email:
                    await self._sheets.share(sid, owner_email, "reader")
                await self._sheets.setup_header(sid, headers())
            except _SHEETS_RETRY_ON:
                logger.exception("sheets_setup_failed", manager_id=manager.id)
            finally:
                _creation_locks.pop(manager.id, None)

        setup_task = asyncio.create_task(
            _setup_sheets(), name=f"sheets-setup-{manager.id}",
        )
        _pending.add(setup_task)
        setup_task.add_done_callback(_pending.discard)
    except _SHEETS_RETRY_ON:
        logger.exception("sheets_create_failed", manager_id=manager.id)
        sid = None
```

This way: create (~1s) + save id (~0.5s) = ~1.5s blocking. Share + header = background.

- [ ] **Step 2: Run tests**

Run: `pytest tests/ -x`
Expected: All pass

- [ ] **Step 3: Commit**

```
git add call_bot/services/sheets_report_service.py
git commit -m "perf: move sheets share+header to background (first disposition 1.5s instead of 11s)

Co-Authored-By: Claude Opus 4.6 (1M context) <noreply@anthropic.com>"
```

---

### Task 3: provide_menu crash resilience

**Files:**
- Modify: `libs/common/provide_menu.py`
- Create: `tests/libs/common/test_provide_menu_resilience.py`

- [ ] **Step 1: Write failing test**

```python
"""Tests for provide_menu startup resilience."""

from unittest.mock import AsyncMock, MagicMock

from aiogram import Dispatcher, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.storage.memory import MemoryStorage


class TestProvideMenuResilience:
    async def test_startup_continues_on_telegram_error(self) -> None:
        """Bot should not crash if topic is unreachable."""
        from libs.common.provide_menu import register_menu_hooks

        router = Router(name="test_menu")

        # Mock Redis
        redis_mock = AsyncMock()
        redis_mock.get = AsyncMock(return_value=None)
        container_mock = AsyncMock()
        container_mock.get = AsyncMock(return_value=redis_mock)

        register_menu_hooks(
            router,
            group_id=-1001234,
            thread_id=42,
            header="Test",
            keyboard=MagicMock(),
            log_prefix="test",
        )

        dp = Dispatcher(storage=MemoryStorage())
        dp["dishka_container"] = container_mock
        dp.include_router(router)

        bot = AsyncMock()
        bot.send_message = AsyncMock(
            side_effect=TelegramBadRequest(
                method=MagicMock(), message="Bad Request: chat not found",
            ),
        )

        # Should NOT raise — bot continues without menu
        await dp.emit_startup(bot=bot, dispatcher=dp)
```

- [ ] **Step 2: Run test — should FAIL (currently crashes)**

Run: `pytest tests/libs/common/test_provide_menu_resilience.py -v`
Expected: FAIL — TelegramBadRequest propagates

- [ ] **Step 3: Wrap on_startup in try/except**

In `libs/common/provide_menu.py`, modify `on_startup` (line 84):

```python
@router.startup()
async def on_startup(bot: Bot, **kwargs: object) -> None:
    if group_id is None or thread_id is None:
        return
    try:
        container = kwargs["dispatcher"]["dishka_container"]  # type: ignore[index]
        redis: Redis = await container.get(Redis)
        key = _redis_key(log_prefix)

        # Delete old menu left after crash/SIGKILL
        old_raw: str | None = await redis.get(key)  # type: ignore[assignment]
        if old_raw is not None:
            await _delete_old_menu(
                bot, group_id=group_id, msg_id=int(old_raw), log_prefix=log_prefix,
            )
            logger.info("topic_old_menu_cleaned", domain=log_prefix, old_msg_id=old_raw)

        # Send new menu
        menu_msg_id = await provide_menu(
            bot,
            group_id=group_id,
            thread_id=thread_id,
            header=header,
            keyboard=keyboard,
            log_prefix=log_prefix,
        )
        if menu_msg_id is not None:
            await redis.set(key, str(menu_msg_id))
        logger.info(
            "topic_startup_complete",
            domain=log_prefix,
            menu_msg_id=menu_msg_id,
        )
    except Exception:
        logger.exception("topic_startup_failed", domain=log_prefix)
```

- [ ] **Step 4: Run test — should PASS**

Run: `pytest tests/libs/common/test_provide_menu_resilience.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```
git add libs/common/provide_menu.py tests/libs/common/test_provide_menu_resilience.py
git commit -m "fix: provide_menu startup does not crash bot on Telegram error

Co-Authored-By: Claude Opus 4.6 (1M context) <noreply@anthropic.com>"
```

---

### Task 4: bot_info get+compare test

**Files:**
- Create: `tests/libs/common/test_bot_info.py`

- [ ] **Step 1: Write tests**

```python
"""Tests for setup_bot_info — get+compare before set."""

from unittest.mock import AsyncMock, MagicMock


class TestSetupBotInfo:
    async def test_skips_set_when_values_unchanged(self) -> None:
        """set_my_name not called when current name matches desired."""
        from libs.bot_info import setup_bot_info

        bot = AsyncMock()
        bot.get_my_name = AsyncMock(return_value=MagicMock(name="TestBot"))
        bot.get_my_description = AsyncMock(return_value=MagicMock(description="Desc RU"))
        bot.get_my_short_description = AsyncMock(
            return_value=MagicMock(short_description="Short RU"),
        )

        await setup_bot_info(
            bot,
            name="TestBot",
            description_ru="Desc RU",
            description_uz="Desc UZ",
            short_description_ru="Short RU",
            short_description_uz="Short UZ",
        )

        bot.set_my_name.assert_not_awaited()
        bot.set_my_description.assert_not_awaited()
        bot.set_my_short_description.assert_not_awaited()
        bot.delete_my_commands.assert_awaited_once()

    async def test_calls_set_when_name_differs(self) -> None:
        """set_my_name called when current name differs from desired."""
        from libs.bot_info import setup_bot_info

        bot = AsyncMock()
        bot.get_my_name = AsyncMock(return_value=MagicMock(name="OldName"))
        bot.get_my_description = AsyncMock(return_value=MagicMock(description="Desc RU"))
        bot.get_my_short_description = AsyncMock(
            return_value=MagicMock(short_description="Short RU"),
        )

        await setup_bot_info(
            bot,
            name="NewName",
            description_ru="Desc RU",
            description_uz="Desc UZ",
            short_description_ru="Short RU",
            short_description_uz="Short UZ",
        )

        bot.set_my_name.assert_awaited_once_with("NewName")
```

- [ ] **Step 2: Run tests**

Run: `pytest tests/libs/common/test_bot_info.py -v`
Expected: 2 PASS (implementation already done)

- [ ] **Step 3: Commit**

```
git add tests/libs/common/test_bot_info.py
git commit -m "test: add setup_bot_info get+compare tests

Co-Authored-By: Claude Opus 4.6 (1M context) <noreply@anthropic.com>"
```

---

### Task 5: Msg 3 not overwritten — batch = new message

**Files:**
- Modify: `call_bot/features/trainee/handlers/batch.py`

- [ ] **Step 1: Modify on_understood to always send new message**

Replace the batch rendering section in `on_understood`. Instead of using existing `msg_id` from Redis to edit, always send a new message:

```python
    # After batch loaded and saved...

    states = await call_state.get_batch_states(telegram_id, batch)
    text, flags = format_batch_text(batch, states)
    kb = build_batch_keyboard(batch, states, flags.all_processed)
    new_msg = await callback.bot.send_message(
        telegram_id, text, reply_markup=kb,
    )
    await trainee_session.save_msg_id(telegram_id, new_msg.message_id)
    await callback.answer()
```

Same for BatchExhaustedError path — always send new message:

```python
    except BatchExhaustedError:
        new_msg = await callback.bot.send_message(
            telegram_id,
            BatchListTemplates.batch_empty(),
        )
        await trainee_session.save_msg_id(telegram_id, new_msg.message_id)
        await callback.answer()
        return
```

The full `on_understood` after changes:

```python
@router.callback_query(TraineeAction.filter(F.action == "understood"))
@inject
async def on_understood(
    callback: CallbackQuery,
    trainee_session: FromDishka[RedisTraineeSession],
    call_state: FromDishka[RedisCallState],
    batch_service: FromDishka[BatchFetcher],
    manager_reader: FromDishka[ManagerRoleReader],
) -> None:
    """User acknowledged onboarding — load batch and show list."""
    assert callback.bot is not None
    assert isinstance(callback.message, Message)
    telegram_id = callback.from_user.id

    # Remove "Понятно" keyboard from current message
    await callback.message.edit_reply_markup(reply_markup=None)

    # Resume from saved cursor if exists (returning trainee)
    last_id = await trainee_session.get_last_contact_id(telegram_id)
    if last_id is None:
        managers = await manager_reader.get_active_by_role(ManagerRole.TRAINEE)
        managers_sorted = sorted(managers, key=attrgetter("id"))
        manager_index = next(
            i for i, m in enumerate(managers_sorted) if m.telegram_id == telegram_id
        )
        last_id = await batch_service.calc_start_position(
            manager_index=manager_index,
            manager_count=len(managers_sorted),
        )

    try:
        contacts = await batch_service.get_batch(
            telegram_id=telegram_id,
            last_contact_id=last_id,
        )
    except BatchExhaustedError:
        new_msg = await callback.bot.send_message(
            telegram_id,
            BatchListTemplates.batch_empty(),
        )
        await trainee_session.save_msg_id(telegram_id, new_msg.message_id)
        await callback.answer()
        return

    batch = [c.id for c in contacts]
    last_contact_id = contacts[-1].id
    await trainee_session.save_batch(telegram_id, batch, last_contact_id)
    logger.info(
        "batch_loaded",
        telegram_id=telegram_id,
        batch_size=len(batch),
        last_contact_id=last_contact_id,
    )

    states = await call_state.get_batch_states(telegram_id, batch)
    text, flags = format_batch_text(batch, states)
    kb = build_batch_keyboard(batch, states, flags.all_processed)
    new_msg = await callback.bot.send_message(
        telegram_id, text, reply_markup=kb,
    )
    await trainee_session.save_msg_id(telegram_id, new_msg.message_id)
    await callback.answer()
```

- [ ] **Step 2: Run tests**

Run: `pytest tests/call_bot/features/trainee/ -v`
Expected: All pass

- [ ] **Step 3: Run full suite**

Run: `pytest tests/ -x`
Expected: All pass

- [ ] **Step 4: Commit**

```
git add call_bot/features/trainee/handlers/batch.py
git commit -m "fix: on_understood sends new message for batch instead of editing msg 3

Msg 3 (После звонка) stays in chat as instruction text.
Batch list = separate new message below it.

Co-Authored-By: Claude Opus 4.6 (1M context) <noreply@anthropic.com>"
```

---

### Task 6: Final integration — lint + full test suite

- [ ] **Step 1: Run ruff**

Run: `ruff check call_bot/ libs/ tests/ --fix`

- [ ] **Step 2: Run mypy**

Run: `mypy call_bot/services/sheets_report_service.py libs/middleware/dispatcher/throttle.py libs/common/provide_menu.py main.py`

- [ ] **Step 3: Run full tests**

Run: `pytest tests/ -x -v`
Expected: All pass

- [ ] **Step 4: Commit lint fixes if any**

```
git add -A
git commit -m "style(phase68): lint fixes

Co-Authored-By: Claude Opus 4.6 (1M context) <noreply@anthropic.com>"
```

---

### Task 7: Update specs and rules

- [ ] **Step 1: Update docs/call/trainee/onboarding.md**

Add: "on_understood всегда отправляет новое сообщение для батча. Msg 3 остаётся в чате как текст (кнопка убирается)."

- [ ] **Step 2: Update .claude/rules/middleware.md**

Add ThrottleMiddleware: "ThrottleMiddleware — `libs/middleware/dispatcher/throttle.py`, registered on `dp.callback_query.middleware()`. In-memory TTLCache(1s), blocks duplicate callback_query per user+data. No Redis."

- [ ] **Step 3: Commit**

```
git add docs/call/trainee/onboarding.md .claude/rules/middleware.md
git commit -m "docs(phase68): update specs with throttle, msg 3 behavior

Co-Authored-By: Claude Opus 4.6 (1M context) <noreply@anthropic.com>"
```
