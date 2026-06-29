# Phase 14 — Manager Feature Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Merge `manager_start/` + `manager_dialog/` into unified `features/manager/` with access control and content filtering middleware.

**Architecture:** Two middleware on split routers — ManagerAccessMiddleware on parent (DB-driven access check with TTLCache) + ContentFilterMiddleware on dialog sub-router (block all messages). Sub-router order critical: start_router BEFORE dialog. Same self-contained pattern as `features/topic/`. Shared `schedule_delete()` extracted to `common/`.

**Tech Stack:** aiogram BaseMiddleware, Dishka DI, cachetools TTLCache, structlog

---

### Task 1: Update docs — architecture plan + rules

**Files:**
- Modify: `call-bot-architecture-plan.md`
- Modify: `.claude/rules/development-plan.md`
- Modify: `.claude/rules/architecture.md`
- Modify: `.claude/rules/handlers.md`
- Modify: `call_bot/features/__init__.py`

**Step 1: Update `call-bot-architecture-plan.md`**

Section 6.5 (ManagerAccessMiddleware) — replace with:
```markdown
### 6.5 ManagerAccessMiddleware

Middleware на роутере `features/manager/`. Проверяет при каждом сообщении:
- telegram_id не в managers → "Сизда рухсат йўқ" (один раз, потом молчит 24ч через TTLCache)
- is_active=false → "Сизнинг рухсатингиз бекор қилинган" (один раз, потом молчит 24ч)
- is_active=true → пропустить, передать manager в data["manager"]

Сообщения НЕ удаляются (личный чат, никто больше не видит).
TTLCache(maxsize=10_000, ttl=86400) — после первого ответа молчит 24ч.
```

Section 6.6 (Catch-all) — replace with:
```markdown
### 6.6 ContentFilterMiddleware

Middleware на dialog sub-router внутри `features/manager/` (только message, НЕ callback_query).
/start ловится раньше (handlers/start.py) — до dialog не доходит.
Любое сообщение дошедшее до dialog = мусор → "Бу ботда ёзиш мумкин эмас" → оба удаляются через 3 сек.
Проверка content_type не нужна — блокируется всё.

Отдельной фичи `cleanup/` нет — фильтрация внутри `manager/`.
```

Section 9.2 — replace `manager_access/` + `cleanup/` block with:
```
│       ├── manager/                    # Manager private chat (Phase 14)
│       │   ├── __init__.py             # setup() → Router + AccessMW(parent) + Dialog(+ContentFilterMW)
│       │   ├── states.py              # ManagerSG (batch_list, contact_card, call_result)
│       │   ├── templates.py           # ManagerTemplates — all texts (access + filter + dialog + start)
│       │   ├── middleware/
│       │   │   ├── access.py          # ManagerAccessMiddleware + TTLCache (на parent)
│       │   │   └── content_filter.py  # ContentFilterMiddleware (на dialog sub-router)
│       │   ├── handlers/
│       │   │   ├── __init__.py        # register_all(router) — start_router ПЕРВЫЙ
│       │   │   └── start.py           # /start → dialog_manager.start()
│       │   └── dialog/
│       │       ├── __init__.py        # create_dialog() → Dialog (3 windows)
│       │       └── windows/
│       │           ├── batch_list.py
│       │           ├── contact_card.py
│       │           └── call_result.py
```

Remove `manager_start/` and `manager_dialog/` entries from section 9.2.

Section 9.4 — remove `cleanup` reference from PRIORITY.

Section 12 (Middleware) — update feature middleware table:
```markdown
| **ManagerAccessMiddleware** | `features/manager/` (parent router) | Проверка telegram_id + is_active + TTLCache |
| **ContentFilterMiddleware** | `features/manager/` (dialog sub-router) | Блокировка всех сообщений дошедших до dialog |
```

**Step 2: Update `.claude/rules/development-plan.md`**

Phase 14 row: change description to `features/manager/ — объединение manager_start+manager_dialog, ManagerAccessMiddleware, ContentFilterMiddleware, schedule_delete в common/`

**Step 3: Update `.claude/rules/architecture.md`**

Project Structure — replace `manager_access/`, `cleanup/`, `manager_start/`, `manager_dialog/` entries with `manager/` block. Remove `states/manager.py` entry. Add `common/schedule_delete.py`.

**Step 4: Update `.claude/rules/handlers.md`**

Add rules:
```
22. **ManagerAccessMiddleware** — `features/manager/middleware/access.py`. On parent router (message + callback_query). DB check via `ManagerReader` → TTLCache(maxsize=10_000, ttl=86400) for denied users. `data["manager"] = manager` for active. Messages NOT deleted in private chat
23. **ContentFilterMiddleware** — `features/manager/middleware/content_filter.py`. On dialog sub-router (message only, NOT callback_query). Blocks ALL messages reaching dialog — /start caught earlier by handlers/start.py. Reply + `schedule_delete()` both after 3s. No content_type check needed
24. **Manager sub-router order is critical** — `register_all(router)` includes `start_router` FIRST, then `dialog` SECOND. /start must be caught before dialog, otherwise ContentFilterMiddleware on dialog blocks it
25. **Manager middleware placement** — ManagerAccessMiddleware on parent router (access gate), ContentFilterMiddleware on dialog sub-router (cleanup gate)
```

**Step 5: Update `call_bot/features/__init__.py`**

Remove `"cleanup": 999` from PRIORITY dict (cleanup feature no longer exists).

**Step 6: Commit**

```bash
git add call-bot-architecture-plan.md .claude/rules/ call_bot/features/__init__.py
git commit -m "docs: update architecture plan and rules for Phase 14 manager feature"
```

---

### Task 2: Add cachetools dependency

**Step 1: Add dependency**

```bash
uv add cachetools
```

**Step 2: Add type stubs**

```bash
uv add --group dev types-cachetools
```

**Step 3: Verify import works**

```bash
python -c "from cachetools import TTLCache; c = TTLCache(maxsize=10, ttl=60); print('OK')"
```

**Step 4: Commit**

```bash
git add pyproject.toml uv.lock
git commit -m "build: add cachetools dependency for TTLCache"
```

---

### Task 3: Extract schedule_delete to common/

**Files:**
- Create: `call_bot/common/schedule_delete.py`
- Modify: `call_bot/features/topic/middleware/topic_access.py` — remove `schedule_delete`, `_delete_after`, `_pending`; import from common
- Test: `tests/common/test_schedule_delete.py`

**Step 1: Write the test**

```python
"""Tests for schedule_delete utility."""

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

from call_bot.common.schedule_delete import schedule_delete


class TestScheduleDelete:
    @pytest.mark.asyncio
    async def test_schedules_deletion(self) -> None:
        """Messages are deleted after delay."""
        bot = MagicMock()
        bot.delete_messages = AsyncMock()

        schedule_delete(bot, chat_id=123, message_ids=[1, 2], delay=0.01)
        await asyncio.sleep(0.05)

        bot.delete_messages.assert_called_once_with(123, [1, 2])

    @pytest.mark.asyncio
    async def test_suppresses_deletion_errors(self) -> None:
        """Errors during deletion are logged, not raised."""
        bot = MagicMock()
        bot.delete_messages = AsyncMock(side_effect=Exception("API error"))

        schedule_delete(bot, chat_id=123, message_ids=[1], delay=0.01)
        await asyncio.sleep(0.05)
        # No exception raised — test passes

    @pytest.mark.asyncio
    async def test_empty_message_ids(self) -> None:
        """Empty list — no API call."""
        bot = MagicMock()
        bot.delete_messages = AsyncMock()

        schedule_delete(bot, chat_id=123, message_ids=[], delay=0.01)
        await asyncio.sleep(0.05)

        bot.delete_messages.assert_not_called()
```

**Step 2: Run test to verify it fails**

```bash
pytest tests/common/test_schedule_delete.py -v
```
Expected: FAIL — `call_bot.common.schedule_delete` not found.

**Step 3: Create `call_bot/common/schedule_delete.py`**

```python
"""Shared schedule_delete — auto-delete messages after a delay.

Used by TopicAccessMiddleware and ContentFilterMiddleware.
Fire-and-forget safe: tasks tracked in _pending set.
"""

import asyncio
from collections.abc import Sequence
from typing import Any

import structlog

logger = structlog.get_logger(__name__)

_pending: set[asyncio.Task[None]] = set()


async def _delete_after(
    bot: Any, chat_id: int, message_ids: Sequence[int], delay: float,
) -> None:
    """Wait then delete messages."""
    await asyncio.sleep(delay)
    try:
        await bot.delete_messages(chat_id, list(message_ids))
    except Exception:
        logger.debug("auto_delete_failed", chat_id=chat_id, count=len(message_ids))


def schedule_delete(
    bot: Any,
    chat_id: int,
    message_ids: Sequence[int],
    delay: float = 3.0,
) -> None:
    """Schedule message deletion after delay. Fire-and-forget safe."""
    if not message_ids:
        return
    task = asyncio.create_task(_delete_after(bot, chat_id, message_ids, delay))
    _pending.add(task)
    task.add_done_callback(_pending.discard)
```

**Step 4: Create `tests/common/__init__.py`**

Empty file.

**Step 5: Run tests**

```bash
pytest tests/common/test_schedule_delete.py -v
```
Expected: 3 PASS.

**Step 6: Update TopicAccessMiddleware — import from common**

In `call_bot/features/topic/middleware/topic_access.py`:
- Remove `_pending`, `_delete_after`, `schedule_delete` (lines 23-46)
- Add import: `from call_bot.common.schedule_delete import schedule_delete`

**Step 7: Run topic tests to verify nothing broke**

```bash
pytest tests/features/topic/ -v
```
Expected: all PASS.

**Step 8: Commit**

```bash
git add call_bot/common/ tests/common/ call_bot/features/topic/middleware/topic_access.py
git commit -m "refactor: extract schedule_delete to common module"
```

---

### Task 4: Create manager feature scaffold — states + templates

**Files:**
- Create: `call_bot/features/manager/__init__.py` (empty placeholder)
- Create: `call_bot/features/manager/states.py`
- Create: `call_bot/features/manager/templates.py`
- Test: `tests/features/manager/test_templates.py`

**Step 1: Write templates test**

```python
"""Tests for trainee feature templates."""

from unittest.mock import patch

import pytest

from call_bot.features.trainee.templates import ManagerTemplates


class TestManagerTemplates:
    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_no_access(self, lang: str) -> None:
        settings = type("S", (), {"bot_lang": lang})()
        with patch("call_bot.i18n.get_settings", return_value=settings):
            result = ManagerTemplates.no_access()
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_deactivated(self, lang: str) -> None:
        settings = type("S", (), {"bot_lang": lang})()
        with patch("call_bot.i18n.get_settings", return_value=settings):
            result = ManagerTemplates.deactivated()
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.parametrize("lang", ["ru", "uz"])
    def test_text_only(self, lang: str) -> None:
        settings = type("S", (), {"bot_lang": lang})()
        with patch("call_bot.i18n.get_settings", return_value=settings):
            result = ManagerTemplates.text_only()
        assert isinstance(result, str)
        assert len(result) > 0
```

**Step 2: Run test to verify it fails**

```bash
pytest tests/features/trainee/test_templates.py -v
```

**Step 3: Create `call_bot/features/manager/states.py`**

```python
"""Manager dialog states."""

from aiogram.fsm.state import State, StatesGroup


class ManagerSG(StatesGroup):
    """Three-window trainee flow: batch list -> contact card -> call result."""

    batch_list = State()
    contact_card = State()
    call_result = State()
```

**Step 4: Create `call_bot/features/manager/templates.py`**

```python
"""Manager feature templates — access, content filter, dialog, start."""

from dataclasses import dataclass

from call_bot.i18n import _t

_CARD_HEADER_RU = "\U0001f4cb Карточка контакта"
_CARD_HEADER_UZ = "\U0001f4cb Kontakt kartasi"


@dataclass(frozen=True, slots=True)
class ManagerTemplates:
    """All user-facing texts for the trainee feature."""

    # --- Access middleware ---

    @staticmethod
    def no_access() -> str:
        return _t(
            ru="У вас нет доступа",
            uz="Сизда рухсат йўқ",
        )

    @staticmethod
    def deactivated() -> str:
        return _t(
            ru="Ваш доступ отключён",
            uz="Сизнинг рухсатингиз бекор қилинган",
        )

    # --- Content filter middleware ---

    @staticmethod
    def text_only() -> str:
        return _t(
            ru="В этом боте нельзя писать",
            uz="Бу ботда ёзиш мумкин эмас",
        )

    # --- Start handler ---

    @staticmethod
    def instruction() -> str:
        return _t(
            ru=(
                "Добро пожаловать! Нажмите кнопку ниже, "
                "чтобы получить список контактов для обзвона."
            ),
            uz=(
                "Xush kelibsiz! Qo'ng'iroq uchun kontaktlar "
                "ro'yxatini olish uchun quyidagi tugmani bosing."
            ),
        )

    # --- Dialog: batch list ---

    @staticmethod
    def batch_header(*, count: int) -> str:
        return _t(
            ru=f"\U0001f4cb Контакты для обзвона ({count}):",
            uz=f"\U0001f4cb Qo'ng'iroq uchun kontaktlar ({count}):",
        )

    @staticmethod
    def batch_empty() -> str:
        return _t(
            ru="\u2705 Нет контактов для обзвона. Все контакты обработаны!",
            uz=(
                "\u2705 Qo'ng'iroq uchun kontaktlar yo'q."
                " Barcha kontaktlar qayta ishlangan!"
            ),
        )

    # --- Dialog: contact card ---

    @staticmethod
    def contact_card(
        *,
        phone: str,
        name: str | None,
        city: str | None,
        age: int | None,
        height: int | None,
        weight: int | None,
        children_count: int | None,
        cesarean_count: str | None,
        blood_type: str | None,
    ) -> str:
        header = _t(ru=_CARD_HEADER_RU, uz=_CARD_HEADER_UZ)
        lines: list[str] = [header]
        lines.append(f"\U0001f4de {phone}")
        if name is not None:
            lines.append(f"\U0001f464 {name}")
        if city is not None:
            lines.append(f"\U0001f3d9 {city}")
        if age is not None:
            label = _t(ru="Возраст", uz="Yosh")
            lines.append(f"\U0001f382 {label}: {age}")
        if height is not None:
            label = _t(ru="Рост", uz="Bo'y")
            lines.append(f"\U0001f4cf {label}: {height} " + _t(ru="см", uz="sm"))
        if weight is not None:
            label = _t(ru="Вес", uz="Vazn")
            lines.append(f"\u2696\ufe0f {label}: {weight} " + _t(ru="кг", uz="kg"))
        if children_count is not None:
            label = _t(ru="Детей", uz="Bolalar")
            lines.append(f"\U0001f476 {label}: {children_count}")
        if cesarean_count is not None:
            label = _t(ru="Кесарево", uz="Kesarevo")
            lines.append(f"\U0001f3e5 {label}: {cesarean_count}")
        if blood_type is not None:
            label = _t(ru="Группа крови", uz="Qon guruhi")
            lines.append(f"\U0001fa78 {label}: {blood_type}")
        return "\n".join(lines)

    # --- Dialog: call result ---

    @staticmethod
    def call_result_saved(*, reached: bool) -> str:
        if reached:
            return _t(
                ru="\u2705 Результат сохранён: Дозвонилась",
                uz="\u2705 Natija saqlandi: Qo'ng'iroqqa javob berdi",
            )
        return _t(
            ru="\u274c Результат сохранён: Не дозвонилась",
            uz="\u274c Natija saqlandi: Qo'ng'iroqqa javob bermadi",
        )

    @staticmethod
    def result_header() -> str:
        return _t(
            ru="\u260e\ufe0f Результат звонка:",
            uz="\u260e\ufe0f Qo'ng'iroq natijasi:",
        )

    # --- Dialog: buttons ---

    @staticmethod
    def btn_call() -> str:
        return _t(ru="\U0001f4de Позвонить", uz="\U0001f4de Qo'ng'iroq qilish")

    @staticmethod
    def btn_result() -> str:
        return _t(ru="\u270d\ufe0f Результат", uz="\u270d\ufe0f Natija")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="\u25c0\ufe0f К списку", uz="\u25c0\ufe0f Ro'yxatga")

    @staticmethod
    def btn_reached() -> str:
        return _t(
            ru="\u2705 Дозвонилась",
            uz="\u2705 Javob berdi",
        )

    @staticmethod
    def btn_not_reached() -> str:
        return _t(
            ru="\u274c Не дозвонилась",
            uz="\u274c Javob bermadi",
        )
```

**Step 5: Create `call_bot/features/manager/__init__.py`** (placeholder)

```python
"""Manager feature — private chat with access control."""
```

Create `tests/features/manager/__init__.py` — empty file.

**Step 6: Run tests**

```bash
pytest tests/features/trainee/test_templates.py -v
```
Expected: 6 PASS.

**Step 7: Commit**

```bash
git add call_bot/features/trainee/ tests/features/trainee/
git commit -m "feat(manager): add states and templates for manager feature"
```

---

### Task 5: Create ManagerAccessMiddleware

**Files:**
- Create: `call_bot/features/manager/middleware/__init__.py`
- Create: `call_bot/features/manager/middleware/access.py`
- Test: `tests/features/manager/test_access_middleware.py`

**Step 1: Write the test**

```python
"""Tests for ManagerAccessMiddleware."""

from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.types import Message
from dishka.integrations.aiogram import CONTAINER_NAME

from call_bot.features.trainee.middleware.access import ManagerAccessMiddleware
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager

MANAGER_TG_ID = 111
UNKNOWN_TG_ID = 999


def _make_manager(
        *,
        telegram_id: int = MANAGER_TG_ID,
        is_active: bool = True,
        role: ManagerRole = ManagerRole.MANAGER,
) -> Manager:
    return Manager(
        id=1,
        telegram_id=telegram_id,
        name="Test",
        real_name=None,
        role=role,
        is_active=is_active,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


def _make_message(user_id: int) -> MagicMock:
    msg = MagicMock(spec=Message)
    msg.from_user = MagicMock()
    msg.from_user.id = user_id
    msg.chat = MagicMock()
    msg.chat.id = user_id
    msg.message_id = 100
    msg.answer = AsyncMock()
    msg.bot = MagicMock()
    return msg


def _make_data(reader: AsyncMock) -> dict[str, Any]:
    request_ctx = AsyncMock()
    request_ctx.get = AsyncMock(return_value=reader)
    ctx_manager = AsyncMock()
    ctx_manager.__aenter__ = AsyncMock(return_value=request_ctx)
    ctx_manager.__aexit__ = AsyncMock(return_value=False)
    container = MagicMock()
    container.return_value = ctx_manager
    return {CONTAINER_NAME: container}


@pytest.fixture
def reader() -> AsyncMock:
    r = AsyncMock()
    r.get_by_telegram_id = AsyncMock(return_value=None)
    return r


@pytest.fixture
def handler() -> AsyncMock:
    return AsyncMock(return_value="handler_result")


class TestManagerAccessMiddleware:
    @pytest.mark.asyncio
    async def test_active_manager_passes(
            self, handler: AsyncMock, reader: AsyncMock,
    ) -> None:
        reader.get_by_telegram_id.return_value = _make_manager()
        mw = ManagerAccessMiddleware()
        msg = _make_message(MANAGER_TG_ID)
        data = _make_data(reader)

        result = await mw(handler, msg, data)

        handler.assert_called_once()
        assert result == "handler_result"
        assert data["trainee"].telegram_id == MANAGER_TG_ID

    @pytest.mark.asyncio
    async def test_unknown_user_blocked(
            self, handler: AsyncMock, reader: AsyncMock,
    ) -> None:
        mw = ManagerAccessMiddleware()
        msg = _make_message(UNKNOWN_TG_ID)
        data = _make_data(reader)

        result = await mw(handler, msg, data)

        handler.assert_not_called()
        assert result is None
        msg.answer.assert_called_once()

    @pytest.mark.asyncio
    async def test_deactivated_manager_blocked(
            self, handler: AsyncMock, reader: AsyncMock,
    ) -> None:
        reader.get_by_telegram_id.return_value = _make_manager(is_active=False)
        mw = ManagerAccessMiddleware()
        msg = _make_message(MANAGER_TG_ID)
        data = _make_data(reader)

        result = await mw(handler, msg, data)

        handler.assert_not_called()
        assert result is None
        msg.answer.assert_called_once()

    @pytest.mark.asyncio
    async def test_unknown_user_replied_only_once(
            self, handler: AsyncMock, reader: AsyncMock,
    ) -> None:
        """Second message from same unknown user -> no reply (TTLCache)."""
        mw = ManagerAccessMiddleware()

        msg1 = _make_message(UNKNOWN_TG_ID)
        data1 = _make_data(reader)
        await mw(handler, msg1, data1)

        msg2 = _make_message(UNKNOWN_TG_ID)
        data2 = _make_data(reader)
        await mw(handler, msg2, data2)

        msg1.answer.assert_called_once()
        msg2.answer.assert_not_called()

    @pytest.mark.asyncio
    async def test_non_message_event_passes_through(
            self, handler: AsyncMock, reader: AsyncMock,
    ) -> None:
        """CallbackQuery and other events pass through to handler."""
        mw = ManagerAccessMiddleware()
        event = MagicMock()  # not a Message
        data = _make_data(reader)

        result = await mw(handler, event, data)

        handler.assert_called_once()
        assert result == "handler_result"
```

**Step 2: Run test to verify it fails**

```bash
pytest tests/features/trainee/test_access_middleware.py -v
```

**Step 3: Create `call_bot/features/manager/middleware/__init__.py`**

Empty file.

**Step 4: Create `call_bot/features/manager/middleware/access.py`**

```python
"""ManagerAccessMiddleware — DB-driven access control for private chat.

- Unknown user    -> reply once (TTLCache 24h), then silent
- Deactivated     -> reply once (TTLCache 24h), then silent
- Active trainee  -> data["trainee"], pass to handler
"""

from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject
from cachetools import TTLCache
from dishka import AsyncContainer
from dishka.integrations.aiogram import CONTAINER_NAME

from call_bot.features.trainee.templates import ManagerTemplates
from call_bot.services.protocols import ManagerReader

logger = structlog.get_logger(__name__)

_DAY_SECONDS = 86400


class ManagerAccessMiddleware(BaseMiddleware):
    """Private chat access guard with one-time denial reply."""

    def __init__(self) -> None:
        self._denied: TTLCache[int, None] = TTLCache(
            maxsize=10_000, ttl=_DAY_SECONDS,
        )

    async def __call__(
            self,
            handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
            event: TelegramObject,
            data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message):
            return await handler(event, data)

        user = event.from_user
        if user is None:
            return None

        container: AsyncContainer = data[CONTAINER_NAME]
        async with container() as request_container:
            reader = await request_container.get(ManagerReader)
            manager = await reader.get_by_telegram_id(user.id)

        if manager is None:
            if user.id not in self._denied:
                await event.answer(ManagerTemplates.no_access())
                self._denied[user.id] = None
                logger.info("access_denied", user_id=user.id, reason="not_found")
            return None

        if not manager.is_active:
            if user.id not in self._denied:
                await event.answer(ManagerTemplates.deactivated())
                self._denied[user.id] = None
                logger.info("access_denied", user_id=user.id, reason="deactivated")
            return None

        data["trainee"] = manager
        return await handler(event, data)
```

**Step 5: Run tests**

```bash
pytest tests/features/trainee/test_access_middleware.py -v
```
Expected: 5 PASS.

**Step 6: Commit**

```bash
git add call_bot/features/trainee/middleware/ tests/features/trainee/test_access_middleware.py
git commit -m "feat(manager): add ManagerAccessMiddleware with TTLCache"
```

---

### Task 6: Create ContentFilterMiddleware

**Files:**
- Create: `call_bot/features/manager/middleware/content_filter.py`
- Test: `tests/features/manager/test_content_filter.py`

**Step 1: Write the test**

```python
"""Tests for ContentFilterMiddleware.

Placed on dialog sub-router — blocks ALL messages (any content type).
/start never reaches here (caught by start_router before dialog).
"""

from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.enums import ContentType
from aiogram.types import Message

from call_bot.features.trainee.middleware.content_filter import ContentFilterMiddleware


def _make_message(content_type: str = ContentType.TEXT) -> MagicMock:
    msg = MagicMock(spec=Message)
    msg.content_type = content_type
    msg.chat = MagicMock()
    msg.chat.id = 123
    msg.message_id = 100
    msg.answer = AsyncMock()
    msg.bot = MagicMock()
    return msg


@pytest.fixture
def handler() -> AsyncMock:
    return AsyncMock(return_value="handler_result")


class TestContentFilterMiddleware:
    @pytest.mark.asyncio
    async def test_text_message_blocked(self, handler: AsyncMock) -> None:
        """Any message reaching dialog is junk — text included."""
        mw = ContentFilterMiddleware()
        msg = _make_message(ContentType.TEXT)

        with patch(
                "call_bot.features.trainee.middleware.content_filter.schedule_delete",
        ) as mock_delete:
            result = await mw(handler, msg, {})

        handler.assert_not_called()
        assert result is None
        msg.answer.assert_called_once()
        mock_delete.assert_called_once()

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "content_type",
        [ContentType.PHOTO, ContentType.VIDEO, ContentType.STICKER,
         ContentType.VOICE, ContentType.DOCUMENT, ContentType.VIDEO_NOTE],
    )
    async def test_non_text_blocked(
            self, handler: AsyncMock, content_type: str,
    ) -> None:
        mw = ContentFilterMiddleware()
        msg = _make_message(content_type)

        with patch(
                "call_bot.features.trainee.middleware.content_filter.schedule_delete",
        ):
            result = await mw(handler, msg, {})

        handler.assert_not_called()
        assert result is None

    @pytest.mark.asyncio
    async def test_non_message_passes_through(self, handler: AsyncMock) -> None:
        """CallbackQuery (dialog buttons) pass through freely."""
        mw = ContentFilterMiddleware()
        event = MagicMock()  # not a Message

        result = await mw(handler, event, {})

        handler.assert_called_once()
        assert result == "handler_result"
```

**Step 2: Run test to verify it fails**

```bash
pytest tests/features/trainee/test_content_filter.py -v
```

**Step 3: Create `call_bot/features/manager/middleware/content_filter.py`**

```python
"""ContentFilterMiddleware — blocks ALL messages on dialog sub-router.

Placed on dialog sub-router (message only, NOT callback_query).
/start is caught earlier by handlers/start.py — never reaches dialog.
Any message reaching dialog = junk → reply + schedule_delete both after 3s.
"""

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject

from call_bot.common.schedule_delete import schedule_delete
from call_bot.features.trainee.templates import ManagerTemplates


class ContentFilterMiddleware(BaseMiddleware):
    """Block all messages reaching dialog, auto-delete both after 3s."""

    async def __call__(
            self,
            handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
            event: TelegramObject,
            data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message):
            return await handler(event, data)

        # Any message reaching dialog is junk — /start caught by start_router earlier
        reply = await event.answer(ManagerTemplates.text_only())
        schedule_delete(
            event.bot,
            event.chat.id,
            [event.message_id, reply.message_id],
        )
        return None
```

**Step 4: Run tests**

```bash
pytest tests/features/trainee/test_content_filter.py -v
```
Expected: all PASS.

**Step 5: Commit**

```bash
git add call_bot/features/trainee/middleware/content_filter.py tests/features/trainee/test_content_filter.py
git commit -m "feat(manager): add ContentFilterMiddleware"
```

---

### Task 7: Move dialog + start handler into manager feature

**Files:**
- Create: `call_bot/features/manager/dialog/__init__.py`
- Create: `call_bot/features/manager/dialog/windows/batch_list.py`
- Create: `call_bot/features/manager/dialog/windows/contact_card.py`
- Create: `call_bot/features/manager/dialog/windows/call_result.py`
- Create: `call_bot/features/manager/handlers/__init__.py`
- Create: `call_bot/features/manager/handlers/start.py`

**Step 1: Create `call_bot/features/manager/handlers/start.py`**

Copy from `manager_start/__init__.py`, change import to use local `states.py`:

```python
"""Handler: /start — launches the trainee dialog."""

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message
from aiogram_dialog import DialogManager, StartMode

from call_bot.features.trainee.states import ManagerSG

start_router = Router(name="manager_start_handler")


@start_router.message(CommandStart())
async def cmd_start(message: Message, dialog_manager: DialogManager) -> None:
    """Launch the trainee dialog on /start."""
    await dialog_manager.start(ManagerSG.batch_list, mode=StartMode.RESET_STACK)
```

**Step 2: Create `call_bot/features/manager/handlers/__init__.py`**

```python
"""Manager handlers — register all sub-routers."""

from aiogram import Router

from call_bot.features.trainee.handlers.start import start_router


def register_all(router: Router) -> None:
    """Include all handler sub-routers."""
    router.include_router(start_router)
```

**Step 3: Create dialog windows**

Copy the 3 window files from `manager_dialog/windows/` into `manager/dialog/windows/`. In each file, change imports:
- `from call_bot.features.manager_dialog.templates import ManagerDialogTemplates` → `from call_bot.features.manager.templates import ManagerTemplates`
- `from call_bot.states.manager import ManagerSG` → `from call_bot.features.manager.states import ManagerSG`
- Rename `ManagerDialogTemplates` → `ManagerTemplates` in all usages

Create `call_bot/features/manager/dialog/__init__.py` and `call_bot/features/manager/dialog/windows/__init__.py` — empty files.

**Step 4: Create `call_bot/features/manager/dialog/windows/batch_list.py`**

Same as `features/manager_dialog/windows/batch_list.py` with updated imports:
- `from call_bot.features.manager.templates import ManagerTemplates` (was `ManagerDialogTemplates`)
- `from call_bot.features.manager.states import ManagerSG` (was `call_bot.states.manager`)

**Step 5: Create `call_bot/features/manager/dialog/windows/contact_card.py`**

Same pattern — update imports.

**Step 6: Create `call_bot/features/manager/dialog/windows/call_result.py`**

Same pattern — update imports.

**Step 7: Create dialog factory `call_bot/features/manager/dialog/__init__.py`**

```python
"""Manager dialog — three-window flow for contact calling."""

from aiogram_dialog import Dialog, Window
from aiogram_dialog.widgets.text import Format

from call_bot.features.trainee.dialog.windows.batch_list import (
    batch_list_getter,
    batch_list_select,
)
from call_bot.features.trainee.dialog.windows.call_result import (
    NOT_REACHED_BUTTON,
    REACHED_BUTTON,
    RESULT_HEADER,
)
from call_bot.features.trainee.dialog.windows.contact_card import (
    BACK_BUTTON,
    CALL_BUTTON,
    RESULT_BUTTON,
    contact_card_getter,
)
from call_bot.features.trainee.states import ManagerSG


def create_dialog() -> Dialog:
    """Create the trainee dialog with 3 windows."""
    return Dialog(
        Window(
            Format("{batch_header}", when="contacts"),
            Format("{batch_empty}", when="is_empty"),
            batch_list_select,
            getter=batch_list_getter,
            state=ManagerSG.batch_list,
        ),
        Window(
            Format("{card_text}"),
            CALL_BUTTON,
            RESULT_BUTTON,
            BACK_BUTTON,
            getter=contact_card_getter,
            state=ManagerSG.contact_card,
        ),
        Window(
            RESULT_HEADER,
            REACHED_BUTTON,
            NOT_REACHED_BUTTON,
            state=ManagerSG.call_result,
        ),
        name="manager_dialog",
    )
```

**Step 8: Verify dialog imports work**

```bash
python -c "from call_bot.features.manager.dialog import create_dialog; print('OK')"
```

**Step 9: Commit**

```bash
git add call_bot/features/trainee/handlers/ call_bot/features/trainee/dialog/
git commit -m "feat(manager): move dialog and start handler into manager feature"
```

---

### Task 8: Wire up manager feature setup()

**Files:**
- Modify: `call_bot/features/manager/__init__.py`

**Step 1: Write `call_bot/features/manager/__init__.py`**

```python
"""Manager feature — private chat with access control and dialog."""

from aiogram import Router

from call_bot.features.trainee.dialog import create_dialog
from call_bot.features.trainee.handlers import register_all
from call_bot.features.trainee.middleware.access import ManagerAccessMiddleware
from call_bot.features.trainee.middleware.content_filter import ContentFilterMiddleware


def setup() -> Router:
    """Create router with access middleware, content filter, and handlers.

    Sub-router order is critical:
      1. start_router — catches /start
      2. dialog       — ContentFilterMiddleware blocks all other messages
    If dialog is included before start_router, /start will be deleted as junk.
    """
    router = Router(name="trainee")

    # Access gate: blocks non-managers (message + callback_query)
    router.message.outer_middleware(ManagerAccessMiddleware())
    router.callback_query.outer_middleware(ManagerAccessMiddleware())

    # 1. /start handler — MUST be before dialog
    register_all(router)

    # 2. Dialog + ContentFilterMiddleware (blocks junk messages)
    dialog = create_dialog()
    dialog.message.outer_middleware(ContentFilterMiddleware())
    router.include_router(dialog)

    return router
```

**Step 2: Verify auto-discovery picks it up**

```bash
python -c "
from call_bot.features import auto_discover
routers = auto_discover()
names = [r.name for r in routers]
print(names)
assert 'manager' in names
print('OK')
"
```

**Step 3: Commit**

```bash
git add call_bot/features/trainee/__init__.py
git commit -m "feat(manager): wire up setup() with middleware and dialog"
```

---

### Task 9: Delete old features + update tests

**Files:**
- Delete: `call_bot/features/manager_start/` (entire directory)
- Delete: `call_bot/features/manager_dialog/` (entire directory)
- Delete: `call_bot/states/manager.py`
- Modify: `tests/features/test_discovery.py`
- Move/update: tests from `tests/features/manager_dialog/` and `tests/features/manager_start/`

**Step 1: Delete old feature directories**

```bash
rm -rf call_bot/features/manager_start/
rm -rf call_bot/features/manager_dialog/
rm call_bot/states/trainee.py
```

**Step 2: Update `tests/features/test_discovery.py`**

Replace old assertions:
- Remove `from call_bot.features.manager_dialog import setup as setup_dialog`
- Remove `from call_bot.features.manager_start import setup as setup_start`
- Add `from call_bot.features.manager import setup as setup_manager`
- Replace `assert "manager_dialog" in names` and `assert "manager_start" in names` with `assert "manager" in names`
- Update `test_exactly_four_routers` — now 3 routers (admin_upload, manager, topic)
- Remove `TestManagerStartSetup` and `TestManagerDialogSetup` classes
- Add `TestManagerSetup` class

**Step 3: Update/move existing dialog and start tests**

- Move `tests/features/manager_dialog/test_templates.py` content into `tests/features/manager/test_templates.py` (merge with existing)
- Move `tests/features/manager_dialog/test_templates_hypothesis.py` to `tests/features/manager/`
- Update imports in all moved tests: `ManagerDialogTemplates` → `ManagerTemplates`, path `manager_dialog` → `manager`
- Delete `tests/features/manager_dialog/` and `tests/features/manager_start/`
- Update `tests/features/test_batch_list.py`, `tests/features/test_manager_dialog.py`, `tests/features/test_start.py` — update imports
- Update `tests/scenarios/test_manager_flow.py` — update imports
- Update `tests/states/test_manager.py` — update import path

**Step 4: Run all tests**

```bash
pytest -v
```
Expected: all PASS, no import errors.

**Step 5: Commit**

```bash
git add -A
git commit -m "refactor(manager): delete old manager_start, manager_dialog, states/manager"
```

---

### Task 10: Run post-work commands

Run the mandatory post-work sequence:

```bash
# 1. Lint
ruff check . --fix && ruff format . && mypy .

# 2. Tests
pytest -v

# 3. Test quality
# hypothesis + mutmut

# 4. Audit
# complexity, dead code, security, typing

# 5. Commit final fixes

# 6. Update PROGRESS.md
```

Follow `/lint`, `/test`, `/test-quality`, `/audit`, `/commit`, `/progress` skills in exact order.
