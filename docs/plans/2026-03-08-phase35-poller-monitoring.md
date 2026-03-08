# Phase 35: Poller Monitoring + Instruction Update — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Extract poller registry to shared module for monitoring visibility, add topic menu button showing active pollers, rewrite onboarding instruction text.

**Architecture:** Module-level poller registry (`common/active_pollers.py`) with `NamedTuple` records replaces `_active_pollers` dict in `call_poller.py`. Topic callback handler reads registry and sends formatted message. No DB, no FSM state, no new protocols needed.

**Tech Stack:** Python 3.13+, aiogram callbacks, structlog, NamedTuple

---

### Task 1: Create `common/active_pollers.py` — registry module

**Files:**
- Create: `call_bot/common/active_pollers.py`
- Test: `tests/common/test_active_pollers.py`

**Step 1: Write tests for the registry**

```python
"""Tests for active poller registry."""

import asyncio
import time
from collections.abc import Generator

import pytest

from call_bot.common.active_pollers import (
    PollerInfo,
    cancel_poller,
    get_active_pollers,
    register_poller,
    unregister_poller,
)


@pytest.fixture(autouse=True)
def _clean_registry() -> Generator[None]:
    """Clear registry before and after each test."""
    get_active_pollers().clear()
    yield
    for info in get_active_pollers().values():
        info.task.cancel()
    get_active_pollers().clear()


async def _noop() -> None:
    await asyncio.sleep(3600)


class TestRegisterPoller:
    @pytest.mark.asyncio
    async def test_registers_new_poller(self) -> None:
        task = asyncio.create_task(_noop())
        now = time.monotonic()
        register_poller(
            contact_id=42,
            task=task,
            phone="+998901234567",
            telegram_id=111,
            started_at=now,
        )
        pollers = get_active_pollers()
        assert 42 in pollers
        info = pollers[42]
        assert info.task is task
        assert info.phone == "+998901234567"
        assert info.telegram_id == 111
        assert info.started_at == now
        task.cancel()

    @pytest.mark.asyncio
    async def test_overwrites_existing(self) -> None:
        task1 = asyncio.create_task(_noop())
        task2 = asyncio.create_task(_noop())
        register_poller(contact_id=1, task=task1, phone="+1", telegram_id=1, started_at=0)
        register_poller(contact_id=1, task=task2, phone="+2", telegram_id=2, started_at=1)
        assert get_active_pollers()[1].task is task2
        task1.cancel()
        task2.cancel()


class TestUnregisterPoller:
    @pytest.mark.asyncio
    async def test_removes_poller(self) -> None:
        task = asyncio.create_task(_noop())
        register_poller(contact_id=5, task=task, phone="+5", telegram_id=5, started_at=0)
        unregister_poller(5)
        assert 5 not in get_active_pollers()
        task.cancel()

    def test_noop_for_missing_id(self) -> None:
        unregister_poller(999)  # no error


class TestCancelPoller:
    @pytest.mark.asyncio
    async def test_cancels_and_removes(self) -> None:
        task = asyncio.create_task(_noop())
        register_poller(contact_id=7, task=task, phone="+7", telegram_id=7, started_at=0)
        result = cancel_poller(7)
        assert result is True
        assert 7 not in get_active_pollers()
        assert task.cancelled()

    def test_returns_false_for_missing(self) -> None:
        assert cancel_poller(999) is False

    @pytest.mark.asyncio
    async def test_returns_false_for_already_done(self) -> None:
        task = asyncio.create_task(asyncio.sleep(0))
        await task
        register_poller(contact_id=8, task=task, phone="+8", telegram_id=8, started_at=0)
        assert cancel_poller(8) is False


class TestGetActivePollers:
    def test_empty_initially(self) -> None:
        assert get_active_pollers() == {}

    @pytest.mark.asyncio
    async def test_returns_all_registered(self) -> None:
        t1 = asyncio.create_task(_noop())
        t2 = asyncio.create_task(_noop())
        register_poller(contact_id=1, task=t1, phone="+1", telegram_id=1, started_at=0)
        register_poller(contact_id=2, task=t2, phone="+2", telegram_id=2, started_at=1)
        assert len(get_active_pollers()) == 2
        t1.cancel()
        t2.cancel()
```

**Step 2: Run tests — expect FAIL (module doesn't exist)**

Run: `python -m pytest tests/common/test_active_pollers.py -v`
Expected: `ModuleNotFoundError`

**Step 3: Implement the registry**

```python
"""Active poller registry — shared module-level storage for background poller tasks."""

import asyncio
import time
from typing import NamedTuple

import structlog

logger = structlog.get_logger(__name__)


class PollerInfo(NamedTuple):
    """Immutable record for a running poller task."""

    task: asyncio.Task[None]
    started_at: float
    phone: str
    telegram_id: int


_active_pollers: dict[int, PollerInfo] = {}


def register_poller(
    *,
    contact_id: int,
    task: asyncio.Task[None],
    phone: str,
    telegram_id: int,
    started_at: float | None = None,
) -> None:
    """Register a poller task for monitoring. Overwrites if exists."""
    _active_pollers[contact_id] = PollerInfo(
        task=task,
        started_at=started_at if started_at is not None else time.monotonic(),
        phone=phone,
        telegram_id=telegram_id,
    )


def unregister_poller(contact_id: int) -> None:
    """Remove poller from registry (called from done callback)."""
    _active_pollers.pop(contact_id, None)


def cancel_poller(contact_id: int) -> bool:
    """Cancel active poller for contact. Returns True if cancelled."""
    info = _active_pollers.pop(contact_id, None)
    if info is not None and not info.task.done():
        info.task.cancel()
        logger.info("poller_cancelled", contact_id=contact_id)
        return True
    return False


def get_active_pollers() -> dict[int, PollerInfo]:
    """Return active pollers dict for monitoring."""
    return _active_pollers


def poller_done_callback(task: asyncio.Task[None]) -> None:
    """Done callback: unregister from registry + log exceptions."""
    for cid, info in list(_active_pollers.items()):
        if info.task is task:
            _active_pollers.pop(cid, None)
            break
    if not task.cancelled() and (exc := task.exception()):
        logger.exception("poller_task_failed", exc_info=exc)
```

**Step 4: Run tests — expect PASS**

Run: `python -m pytest tests/common/test_active_pollers.py -v`
Expected: all PASS

**Step 5: Commit**

```
feat: add active poller registry (common/active_pollers.py)
```

---

### Task 2: Refactor `call_poller.py` to use registry

**Files:**
- Modify: `call_bot/services/call_poller.py`
- Modify: `call_bot/features/trainee/dialog/windows/contact_card.py` (import change)
- Modify: `tests/services/test_call_poller.py` (import changes)

**Step 1: Update `call_poller.py`**

Remove from `call_poller.py`:
- `_active_pollers` dict
- `_log_task_exception` function
- `cancel_poller` function
- `get_active_pollers` function

Import from registry:
- `from call_bot.common.active_pollers import cancel_poller, get_active_pollers, poller_done_callback, register_poller, unregister_poller`

Change `ensure_polling()`:
```python
def ensure_polling(
    self,
    *,
    contact_id: int,
    phone: str,
    telegram_id: int,
    call_initiated_at: float,
) -> None:
    if contact_id in get_active_pollers():
        return

    task = asyncio.create_task(
        self.poll_until_result(
            phone=phone,
            contact_id=contact_id,
            telegram_id=telegram_id,
            call_initiated_at=call_initiated_at,
        ),
        name=f"poller:{contact_id}",
    )
    task.add_done_callback(poller_done_callback)
    register_poller(
        contact_id=contact_id,
        task=task,
        phone=phone,
        telegram_id=telegram_id,
    )
    logger.info("poller_launched", contact_id=contact_id)
```

Keep `cancel_poller` as re-export for backwards compat:
- Actually NO — update all imports directly. `contact_card.py` already imports `cancel_poller` from `call_poller` — change to import from `common.active_pollers`.

**Step 2: Update `contact_card.py` import**

Change:
```python
from call_bot.services.call_poller import cancel_poller
```
To:
```python
from call_bot.common.active_pollers import cancel_poller
```

**Step 3: Update `test_call_poller.py` imports**

Change all references from `call_bot.services.call_poller._active_pollers` to `call_bot.common.active_pollers` imports. Update the `_clean_pollers` fixture to use registry functions. The fixture should import `get_active_pollers` from `call_bot.common.active_pollers`.

**Step 4: Run existing tests — expect PASS**

Run: `python -m pytest tests/services/test_call_poller.py tests/common/test_active_pollers.py -v`
Expected: all PASS

**Step 5: Commit**

```
refactor: move poller registry to common/active_pollers
```

---

### Task 3: Create monitor templates

**Files:**
- Create: `call_bot/features/topic/templates/monitor.py`
- Modify: `call_bot/features/topic/templates/__init__.py`

**Step 1: Create `monitor.py`**

```python
"""Monitor templates — poller status display."""

import time
from dataclasses import dataclass

from call_bot.common.active_pollers import PollerInfo


@dataclass(frozen=True, slots=True)
class MonitorTemplates:
    """Poller monitoring texts (topic only, Russian)."""

    @staticmethod
    def no_active_pollers() -> str:
        return "Нет активных поллеров"

    @staticmethod
    def poller_list(pollers: dict[int, PollerInfo]) -> str:
        """Format active pollers for display."""
        now = time.monotonic()
        lines: list[str] = [f"📡 Активные поллеры ({len(pollers)}):"]
        for contact_id, info in pollers.items():
            elapsed = int(now - info.started_at)
            minutes, seconds = divmod(elapsed, 60)
            lines.append(
                f"• contact={contact_id}"
                f" | tg={info.telegram_id}"
                f" | {minutes}m {seconds}s"
            )
        return "\n".join(lines)

    @staticmethod
    def btn_pollers() -> str:
        return "📡 Поллеры"
```

Note: phone is NOT shown in output (PII rule). Only `contact_id`, `telegram_id`, elapsed time.

**Step 2: Add to `templates/__init__.py`**

Add import and `__all__` entry:
```python
from call_bot.features.topic.templates.monitor import MonitorTemplates
```

**Step 3: Commit**

```
feat: add monitor templates for poller status
```

---

### Task 4: Create monitor handler + register in menu

**Files:**
- Create: `call_bot/features/topic/handlers/monitor.py`
- Modify: `call_bot/features/topic/handlers/__init__.py`
- Modify: `call_bot/features/topic/menu.py`
- Test: `tests/features/topic/handlers/test_monitor.py`

**Step 1: Write test for monitor handler**

```python
"""Tests for poller monitor topic handler."""

import asyncio
from collections.abc import Generator
from unittest.mock import AsyncMock, patch

import pytest
from aiogram import Dispatcher, F, Router
from aiogram.fsm.storage.memory import MemoryStorage

from call_bot.common.active_pollers import (
    get_active_pollers,
    register_poller,
)
from call_bot.features.topic.callbacks import TopicMenuCallback
from call_bot.features.topic.handlers.monitor import create_router
from tests.mock_server import MockTelegramBot

CHAT_ID = -1001234567890
THREAD_ID = 42
USER_ID = 999


@pytest.fixture(autouse=True)
def _clean_registry() -> Generator[None]:
    get_active_pollers().clear()
    yield
    for info in get_active_pollers().values():
        info.task.cancel()
    get_active_pollers().clear()


@pytest.fixture
def dp() -> Dispatcher:
    dp = Dispatcher(storage=MemoryStorage())
    router = Router(name="test_topic")
    router.include_router(create_router())
    dp.include_router(router)
    return dp


class TestOnPollers:
    @pytest.mark.asyncio
    async def test_no_pollers_shows_alert(self, dp: Dispatcher) -> None:
        async with MockTelegramBot(
            dp,
            chat_id=CHAT_ID,
            chat_type="supergroup",
            message_thread_id=THREAD_ID,
            user_id=USER_ID,
        ) as bot:
            await bot.click_button(
                TopicMenuCallback(action="pollers").pack(),
                message_id=1,
            )
            # callback.answer with show_alert — check no error
            # No message sent to chat (popup only)

    @pytest.mark.asyncio
    async def test_with_pollers_sends_message(self, dp: Dispatcher) -> None:
        task = asyncio.create_task(asyncio.sleep(3600))
        register_poller(
            contact_id=42,
            task=task,
            phone="+998901234567",
            telegram_id=111,
            started_at=0,  # long elapsed — fine for test
        )
        async with MockTelegramBot(
            dp,
            chat_id=CHAT_ID,
            chat_type="supergroup",
            message_thread_id=THREAD_ID,
            user_id=USER_ID,
        ) as bot:
            await bot.click_button(
                TopicMenuCallback(action="pollers").pack(),
                message_id=1,
            )
            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "contact=42" in last.text
            assert "tg=111" in last.text
        task.cancel()
```

**Step 2: Run test — expect FAIL**

Run: `python -m pytest tests/features/topic/handlers/test_monitor.py -v`
Expected: `ModuleNotFoundError` (monitor.py doesn't exist)

**Step 3: Create `monitor.py` handler**

```python
"""Poller monitor — read-only view of active pollers."""

import structlog
from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from call_bot.common.active_pollers import get_active_pollers
from call_bot.features.topic.callbacks import TopicMenuCallback
from call_bot.features.topic.templates import MonitorTemplates

logger = structlog.get_logger(__name__)


def create_router() -> Router:
    """Create monitor sub-router."""
    router = Router(name="topic_monitor")

    @router.callback_query(TopicMenuCallback.filter(F.action == "pollers"))
    async def on_pollers(callback: CallbackQuery) -> None:
        """Show active pollers status."""
        pollers = get_active_pollers()
        if not pollers:
            await callback.answer(
                MonitorTemplates.no_active_pollers(), show_alert=True,
            )
            return

        text = MonitorTemplates.poller_list(pollers)
        msg = callback.message
        assert isinstance(msg, Message)
        await msg.answer(text)
        await callback.answer()
        logger.info("pollers_displayed", count=len(pollers))

    return router
```

**Step 4: Register in `handlers/__init__.py`**

Add import:
```python
from call_bot.features.topic.handlers.monitor import (
    create_router as create_monitor_router,
)
```

Add to `register_all()`:
```python
router.include_router(create_monitor_router())
```

**Step 5: Add menu button in `menu.py`**

Add to `MENU_ITEMS`:
```python
MenuItem(action="pollers", label_fn=MonitorTemplates.btn_pollers),
```

Import `MonitorTemplates` at top of `menu.py`:
```python
from call_bot.features.topic.templates.monitor import MonitorTemplates
```

**Step 6: Run tests — expect PASS**

Run: `python -m pytest tests/features/topic/handlers/test_monitor.py tests/common/test_active_pollers.py -v`
Expected: all PASS

**Step 7: Commit**

```
feat: add poller monitoring button to topic menu
```

---

### Task 5: Rewrite `help_instruction()` in templates.py

**Files:**
- Modify: `call_bot/features/trainee/templates.py`

**Step 1: Update `help_instruction()` method**

Replace the method body with approved text:

```python
@staticmethod
def help_instruction() -> str:
    return _t(
        ru=(
            "Как работать с ботом:\n\n"
            "1. Нажмите «✅ Понятно» — вы получите список из 10 контактов\n"
            "2. Нажмите кнопку с номером (1–10) — откроется карточка контакта\n"
            "3. Нажмите «📞 Позвонить» — начнётся звонок\n"
            "4. Карточка покажет «Звонок идёт...» — ждите результата\n"
            "5. Результат появится автоматически (до 1 минуты):\n"
            "   • ✅ Дозвонилась — разговор состоялся\n"
            "   • 📵 Не ответил / Занят — можно перезвонить\n"
            "6. Если не ответил — нажмите «🔄 Перезвонить» (одна попытка)\n"
            "7. Если карточка зависла дольше минуты —\n"
            "   нажмите «❗❗❗ Сбросить ожидание»\n"
            "   Появится кнопка «Позвонить» — можно попробовать снова\n"
            "8. Вернитесь к списку — нажмите «◀️ К списку»\n"
            "9. Когда все 10 контактов обработаны —\n"
            "   появится кнопка «🔄 Новый список»\n"
            "   Нажмите — получите следующие 10 контактов\n\n"
            "Не спешите нажимать «Сбросить ожидание» —\n"
            "подождите минуту, результат обычно приходит сам."
        ),
        uz=(
            "Bot bilan ishlash:\n\n"
            "1. «✅ Tushunarli» tugmasini bosing — 10 ta kontakt ro'yxati chiqadi\n"
            "2. Raqam tugmasini bosing (1–10) — kontakt kartasi ochiladi\n"
            "3. «📞 Qo'ng'iroq qilish» bosing — qo'ng'iroq boshlanadi\n"
            "4. Kartada «Qo'ng'iroq davom etmoqda...» ko'rsatiladi — natijani kuting\n"
            "5. Natija avtomatik chiqadi (1 daqiqagacha):\n"
            "   • ✅ Javob berdi — suhbat bo'ldi\n"
            "   • 📵 Javob bermadi / Band — qayta qo'ng'iroq qilish mumkin\n"
            "6. Javob bermasa — «🔄 Qayta qo'ng'iroq» bosing (bir urinish)\n"
            "7. Karta 1 daqiqadan ko'p qotib qolsa —\n"
            "   «❗❗❗ Kutishni bekor qilish» bosing\n"
            "   «Qo'ng'iroq qilish» tugmasi chiqadi — qayta urinish mumkin\n"
            "8. Ro'yxatga qaytish — «◀️ Ro'yxatga» bosing\n"
            "9. Barcha 10 kontakt tugagach —\n"
            "   «🔄 Yangi ro'yxat» tugmasi chiqadi\n"
            "   Bosing — keyingi 10 kontakt keladi\n\n"
            "«Kutishni bekor qilish» ni shoshilmang —\n"
            "1 daqiqa kuting, natija odatda o'zi keladi."
        ),
    )
```

**Step 2: Run existing tests**

Run: `python -m pytest tests/ -v -k "help_instruction or onboarding" --no-header`
Expected: PASS (if any tests reference this text, they may need updating)

**Step 3: Commit**

```
feat: rewrite onboarding instruction with full call flow
```

---

### Task 6: Update rules files

**Files:**
- Modify: `.claude/rules/project-structure.md`
- Modify: `.claude/rules/handlers.md`
- Modify: `.claude/rules/topic-handlers.md`

**Step 1: Update `project-structure.md`**

Add under `common/`:
```
  common/active_pollers.py          # PollerInfo(NamedTuple) + register/unregister/cancel/get_active
```

Add under `features/topic/handlers/`:
```
        monitor.py               # monitor_router: on_pollers (active poller count + elapsed)
```

Add under `features/topic/templates/`:
```
        monitor.py               # MonitorTemplates — poller_list, no_active_pollers, btn_pollers
```

**Step 2: Update `handlers.md`**

Update rule #22 to reference `common/active_pollers.py`:
```
22. **Poller task lifecycle** — `CallPollerService.ensure_polling()` in getter (lazy restart), `cancel_poller()` in retry/cancel handlers. Registry in `common/active_pollers.py`: `PollerInfo(NamedTuple)` with `register_poller/unregister_poller/cancel_poller/get_active_pollers`. `poller_done_callback` removes from registry + logs exceptions
```

**Step 3: Update `topic-handlers.md`**

Add note (MEDIUM priority) about monitor handler pattern:
```
11. **Read-only callback handlers** — monitor button (pollers) is callback-only, no FSM state, no ContentFilterMiddleware rule needed. Pattern: `TopicMenuCallback.filter(F.action == "xxx")` → read data → `callback.answer()` (popup) or `msg.answer()` (message). No tracker needed
```

**Step 4: Commit**

```
docs: update rules for Phase 35 (poller registry, monitor handler)
```

---

### Task 7: Full cycle — /lint, /test, /test-quality, /audit

Run the mandatory post-work command sequence.

---

## Summary of all files changed

| Action | File |
|--------|------|
| Create | `call_bot/common/active_pollers.py` |
| Create | `call_bot/features/topic/templates/monitor.py` |
| Create | `call_bot/features/topic/handlers/monitor.py` |
| Create | `tests/common/test_active_pollers.py` |
| Create | `tests/features/topic/handlers/test_monitor.py` |
| Modify | `call_bot/services/call_poller.py` |
| Modify | `call_bot/features/trainee/dialog/windows/contact_card.py` |
| Modify | `call_bot/features/trainee/templates.py` |
| Modify | `call_bot/features/topic/menu.py` |
| Modify | `call_bot/features/topic/handlers/__init__.py` |
| Modify | `call_bot/features/topic/templates/__init__.py` |
| Modify | `tests/services/test_call_poller.py` |
| Modify | `.claude/rules/project-structure.md` |
| Modify | `.claude/rules/handlers.md` |
| Modify | `.claude/rules/topic-handlers.md` |
