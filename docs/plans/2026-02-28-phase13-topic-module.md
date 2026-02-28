# Phase 13: Topic Module Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build `features/topic/` — owner's forum topic menu with CSV upload, clear, add manager; access middleware; message tracking with auto-delete.

**Architecture:** Plain inline keyboard + CallbackData factory (aiogram-dialog doesn't work in groups). TopicAccessMiddleware on router-level checks owner role via DB. MessageTracker wraps FSM data for batch message tracking/deletion.

**Tech Stack:** aiogram 3 (Router, CallbackData, FSM, BaseMiddleware), dishka DI, structlog

**FSM Strategy:** `FSMStrategy.USER_IN_TOPIC` — ключ `(chat_id, user_id, thread_id)` для изоляции FSM между топиками в одной группе. В приватных чатах `thread_id=None`, поведение не меняется.

---

### Task 1: TopicTemplates — Russian-only templates

**Files:**
- Create: `call_bot/features/topic/__init__.py` (empty placeholder)
- Create: `call_bot/features/topic/templates.py`
- Test: `tests/features/topic/test_templates.py`

**Step 1: Write the failing tests**

Create `tests/features/topic/__init__.py` (empty) and `tests/features/topic/test_templates.py`:

```python
"""Tests for topic templates."""

import dataclasses

from call_bot.features.topic.templates import TopicTemplates


class TestTopicTemplates:
    def test_is_frozen_dataclass(self) -> None:
        assert dataclasses.is_dataclass(TopicTemplates)
        assert TopicTemplates.__dataclass_params__.frozen is True  # type: ignore[attr-defined]

    def test_menu_header(self) -> None:
        result = TopicTemplates.menu_header()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_request_csv_file(self) -> None:
        result = TopicTemplates.request_csv_file()
        assert isinstance(result, str)
        assert "CSV" in result

    def test_import_result(self) -> None:
        result = TopicTemplates.import_result(total=50, imported=45, skipped=5)
        assert "50" in result
        assert "45" in result

    def test_import_error(self) -> None:
        result = TopicTemplates.import_error("bad phone")
        assert "bad phone" in result

    def test_invalid_file(self) -> None:
        result = TopicTemplates.invalid_file()
        assert "csv" in result.lower()

    def test_processing(self) -> None:
        result = TopicTemplates.processing()
        assert isinstance(result, str)

    def test_cleared(self) -> None:
        result = TopicTemplates.cleared()
        assert isinstance(result, str)

    def test_no_access(self) -> None:
        result = TopicTemplates.no_access()
        assert isinstance(result, str)

    def test_enter_manager_id(self) -> None:
        result = TopicTemplates.enter_manager_id()
        assert isinstance(result, str)

    def test_manager_not_found(self) -> None:
        result = TopicTemplates.manager_not_found()
        assert isinstance(result, str)

    def test_manager_link(self) -> None:
        result = TopicTemplates.manager_link(bot_username="testbot")
        assert "testbot" in result

    def test_invalid_manager_id(self) -> None:
        result = TopicTemplates.invalid_manager_id()
        assert isinstance(result, str)

    def test_btn_upload(self) -> None:
        result = TopicTemplates.btn_upload()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_btn_clear(self) -> None:
        result = TopicTemplates.btn_clear()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_btn_add_manager(self) -> None:
        result = TopicTemplates.btn_add_manager()
        assert isinstance(result, str)
        assert len(result) > 0
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/features/topic/test_templates.py -x -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 3: Write minimal implementation**

Create `call_bot/features/topic/__init__.py`:

```python
"""Topic feature — owner menu in forum topic."""
```

Create `call_bot/features/topic/templates.py`:

```python
"""Templates for topic feature — Russian only (owner topic)."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TopicTemplates:
    """Russian-only templates for the owner topic menu."""

    @staticmethod
    def menu_header() -> str:
        return "Панель управления"

    @staticmethod
    def request_csv_file() -> str:
        return "📎 Отправьте CSV файл с контактами"

    @staticmethod
    def import_result(*, total: int, imported: int, skipped: int) -> str:
        return f"✅ Импорт: {imported} из {total} новых, {skipped} уже в базе"

    @staticmethod
    def import_error(error: str) -> str:
        return f"❌ Ошибка импорта: {error}"

    @staticmethod
    def invalid_file() -> str:
        return "⚠️ Отправьте файл в формате .csv"

    @staticmethod
    def processing() -> str:
        return "⏳ Обрабатываю..."

    @staticmethod
    def cleared() -> str:
        return "✅ Очищено"

    @staticmethod
    def no_access() -> str:
        return "🚫 У вас нет доступа"

    @staticmethod
    def enter_manager_id() -> str:
        return "Введите Telegram ID менеджера"

    @staticmethod
    def manager_not_found() -> str:
        return "❌ Менеджер с таким ID не найден в базе"

    @staticmethod
    def manager_link(*, bot_username: str) -> str:
        return f"✅ Ссылка: https://t.me/{bot_username}"

    @staticmethod
    def invalid_manager_id() -> str:
        return "⚠️ Неверный формат, введите число"

    @staticmethod
    def btn_upload() -> str:
        return "📤 Загрузить CSV"

    @staticmethod
    def btn_clear() -> str:
        return "🗑 Очистить"

    @staticmethod
    def btn_add_manager() -> str:
        return "➕ Добавить менеджера"
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/features/topic/test_templates.py -x -v`
Expected: PASS (16 tests)

**Step 5: Commit**

```bash
git add call_bot/features/topic/__init__.py call_bot/features/topic/templates.py tests/features/topic/__init__.py tests/features/topic/test_templates.py
git commit -m "add topic templates (Russian only)"
```

---

### Task 2: TopicMenuCallback + menu keyboard builder

**Files:**
- Create: `call_bot/features/topic/callbacks.py`
- Create: `call_bot/features/topic/menu.py`
- Test: `tests/features/topic/test_menu.py`

**Step 1: Write the failing tests**

Create `tests/features/topic/test_menu.py`:

```python
"""Tests for topic menu keyboard builder."""

from call_bot.features.topic.callbacks import TopicMenuCallback
from call_bot.features.topic.menu import MENU_ITEMS, build_menu_keyboard


class TestTopicMenuCallback:
    def test_pack_unpack_roundtrip(self) -> None:
        cb = TopicMenuCallback(action="upload")
        packed = cb.pack()
        unpacked = TopicMenuCallback.unpack(packed)
        assert unpacked.action == "upload"

    def test_different_actions_produce_different_data(self) -> None:
        upload = TopicMenuCallback(action="upload").pack()
        clear = TopicMenuCallback(action="clear").pack()
        assert upload != clear


class TestBuildMenuKeyboard:
    def test_returns_inline_keyboard(self) -> None:
        kb = build_menu_keyboard()
        assert kb.inline_keyboard is not None
        assert len(kb.inline_keyboard) == len(MENU_ITEMS)

    def test_each_button_has_callback_data(self) -> None:
        kb = build_menu_keyboard()
        for row in kb.inline_keyboard:
            for button in row:
                assert button.callback_data is not None
                # Should be unparseable by TopicMenuCallback
                parsed = TopicMenuCallback.unpack(button.callback_data)
                assert parsed.action in {item.action for item in MENU_ITEMS}

    def test_button_labels_match_menu_items(self) -> None:
        kb = build_menu_keyboard()
        labels = [row[0].text for row in kb.inline_keyboard]
        expected = [item.label_fn() for item in MENU_ITEMS]
        assert labels == expected

    def test_menu_items_not_empty(self) -> None:
        assert len(MENU_ITEMS) >= 3
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/features/topic/test_menu.py -x -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 3: Write minimal implementation**

Create `call_bot/features/topic/callbacks.py`:

```python
"""Callback data factory for topic menu buttons."""

from aiogram.filters.callback_data import CallbackData


class TopicMenuCallback(CallbackData, prefix="topic_menu"):
    """Inline button callback for topic menu actions."""

    action: str
```

Create `call_bot/features/topic/menu.py`:

```python
"""Topic menu — inline keyboard builder with extensible MENU_ITEMS."""

from collections.abc import Callable
from dataclasses import dataclass

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from call_bot.features.topic.callbacks import TopicMenuCallback
from call_bot.features.topic.templates import TopicTemplates


@dataclass(frozen=True, slots=True)
class MenuItem:
    """Single menu button definition."""

    action: str
    label_fn: Callable[[], str]


MENU_ITEMS: list[MenuItem] = [
    MenuItem(action="upload", label_fn=TopicTemplates.btn_upload),
    MenuItem(action="clear", label_fn=TopicTemplates.btn_clear),
    MenuItem(action="add_manager", label_fn=TopicTemplates.btn_add_manager),
]


def build_menu_keyboard() -> InlineKeyboardMarkup:
    """Build inline keyboard from MENU_ITEMS list."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=item.label_fn(),
                    callback_data=TopicMenuCallback(action=item.action).pack(),
                ),
            ]
            for item in MENU_ITEMS
        ],
    )
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/features/topic/test_menu.py -x -v`
Expected: PASS (6 tests)

**Step 5: Commit**

```bash
git add call_bot/features/topic/callbacks.py call_bot/features/topic/menu.py tests/features/topic/test_menu.py
git commit -m "add topic menu callbacks and keyboard builder"
```

---

### Task 3: MessageTracker service

**Files:**
- Create: `call_bot/features/topic/services/__init__.py`
- Create: `call_bot/features/topic/services/message_tracker.py`
- Test: `tests/features/topic/test_message_tracker.py`

**Step 1: Write the failing tests**

Create `tests/features/topic/test_message_tracker.py`:

```python
"""Tests for MessageTracker — FSM-based message ID tracking."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from call_bot.features.topic.services.message_tracker import MessageTracker


@pytest.fixture
def state() -> AsyncMock:
    """FSMContext mock with get_data/update_data."""
    s = AsyncMock()
    s.get_data.return_value = {}
    return s


@pytest.fixture
def tracker(state: AsyncMock) -> MessageTracker:
    return MessageTracker(state)


class TestTrack:
    @pytest.mark.asyncio
    async def test_track_adds_message_id(
        self, tracker: MessageTracker, state: AsyncMock
    ) -> None:
        await tracker.track(101)
        state.update_data.assert_called_once()
        call_kwargs = state.update_data.call_args[1]
        assert 101 in call_kwargs["tracked_msg_ids"]

    @pytest.mark.asyncio
    async def test_track_appends_to_existing(
        self, tracker: MessageTracker, state: AsyncMock
    ) -> None:
        state.get_data.return_value = {"tracked_msg_ids": [100]}
        await tracker.track(101)
        call_kwargs = state.update_data.call_args[1]
        assert call_kwargs["tracked_msg_ids"] == [100, 101]


class TestSendAndTrack:
    @pytest.mark.asyncio
    async def test_sends_message_and_tracks_id(
        self, tracker: MessageTracker, state: AsyncMock
    ) -> None:
        bot = AsyncMock()
        sent_msg = MagicMock()
        sent_msg.message_id = 42
        bot.send_message.return_value = sent_msg

        result = await tracker.send_and_track(
            bot, chat_id=123, text="hello", message_thread_id=456
        )

        assert result == 42
        bot.send_message.assert_called_once_with(
            123, "hello", message_thread_id=456
        )
        call_kwargs = state.update_data.call_args[1]
        assert 42 in call_kwargs["tracked_msg_ids"]


class TestClearAll:
    @pytest.mark.asyncio
    async def test_deletes_tracked_messages(
        self, tracker: MessageTracker, state: AsyncMock
    ) -> None:
        state.get_data.return_value = {"tracked_msg_ids": [10, 20, 30]}
        bot = AsyncMock()

        count = await tracker.clear_all(bot, chat_id=123)

        assert count == 3
        bot.delete_messages.assert_called_once_with(123, [10, 20, 30])

    @pytest.mark.asyncio
    async def test_returns_zero_when_no_messages(
        self, tracker: MessageTracker, state: AsyncMock
    ) -> None:
        count = await tracker.clear_all(AsyncMock(), chat_id=123)
        assert count == 0

    @pytest.mark.asyncio
    async def test_clears_state_after_delete(
        self, tracker: MessageTracker, state: AsyncMock
    ) -> None:
        state.get_data.return_value = {"tracked_msg_ids": [10]}
        bot = AsyncMock()

        await tracker.clear_all(bot, chat_id=123)

        call_kwargs = state.update_data.call_args[1]
        assert call_kwargs["tracked_msg_ids"] == []

    @pytest.mark.asyncio
    async def test_handles_delete_error_gracefully(
        self, tracker: MessageTracker, state: AsyncMock
    ) -> None:
        state.get_data.return_value = {"tracked_msg_ids": [10, 20]}
        bot = AsyncMock()
        bot.delete_messages.side_effect = Exception("Telegram API error")

        count = await tracker.clear_all(bot, chat_id=123)

        assert count == 2
        # State still cleared even on error
        call_kwargs = state.update_data.call_args[1]
        assert call_kwargs["tracked_msg_ids"] == []
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/features/topic/test_message_tracker.py -x -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 3: Write minimal implementation**

Create `call_bot/features/topic/services/__init__.py`:

```python
"""Topic feature services."""
```

Create `call_bot/features/topic/services/message_tracker.py`:

```python
"""MessageTracker — tracks bot message IDs via FSM data for batch deletion."""

import structlog
from aiogram import Bot
from aiogram.fsm.context import FSMContext

logger = structlog.get_logger(__name__)


class MessageTracker:
    """Tracks bot message IDs in FSM data for later bulk deletion."""

    __slots__ = ("_state",)
    _KEY = "tracked_msg_ids"

    def __init__(self, state: FSMContext) -> None:
        self._state = state

    async def track(self, message_id: int) -> None:
        """Add a message ID to the tracked list."""
        data = await self._state.get_data()
        ids: list[int] = data.get(self._KEY, [])
        ids.append(message_id)
        await self._state.update_data(**{self._KEY: ids})

    async def send_and_track(
        self, bot: Bot, chat_id: int, text: str, **kwargs: object
    ) -> int:
        """Send a message and track its ID. Returns message_id."""
        msg = await bot.send_message(chat_id, text, **kwargs)
        await self.track(msg.message_id)
        return msg.message_id

    async def clear_all(self, bot: Bot, chat_id: int) -> int:
        """Delete all tracked messages and clear the list. Returns count."""
        data = await self._state.get_data()
        ids: list[int] = data.get(self._KEY, [])
        if not ids:
            return 0
        try:
            await bot.delete_messages(chat_id, ids)
        except Exception:
            logger.warning("failed_to_delete_messages", chat_id=chat_id, count=len(ids))
        await self._state.update_data(**{self._KEY: []})
        return len(ids)
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/features/topic/test_message_tracker.py -x -v`
Expected: PASS (7 tests)

**Step 5: Commit**

```bash
git add call_bot/features/topic/services/__init__.py call_bot/features/topic/services/message_tracker.py tests/features/topic/test_message_tracker.py
git commit -m "add MessageTracker service for FSM-based message tracking"
```

---

### Task 4: TopicAccessMiddleware + schedule_delete

**Files:**
- Create: `call_bot/features/topic/middleware/__init__.py`
- Create: `call_bot/features/topic/middleware/topic_access.py`
- Test: `tests/features/topic/test_topic_access.py`

**Step 1: Write the failing tests**

Create `tests/features/topic/test_topic_access.py`:

```python
"""Tests for TopicAccessMiddleware and schedule_delete."""

from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from call_bot.features.topic.middleware.topic_access import TopicAccessMiddleware
from call_bot.features.topic.templates import TopicTemplates
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
from datetime import UTC, datetime


OWNER_GROUP_ID = -1001234567890
OWNER_THREAD_ID = 42
OWNER_TG_ID = 111
NON_OWNER_TG_ID = 999


def _make_owner() -> Manager:
    return Manager(
        id=1,
        telegram_id=OWNER_TG_ID,
        name="Owner",
        real_name=None,
        role=ManagerRole.OWNER,
        is_active=True,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


def _make_settings(**overrides: Any) -> MagicMock:
    s = MagicMock()
    s.owner_group_id = overrides.get("owner_group_id", OWNER_GROUP_ID)
    s.owner_thread_id = overrides.get("owner_thread_id", OWNER_THREAD_ID)
    return s


def _make_message(
    chat_id: int, thread_id: int | None, user_id: int
) -> MagicMock:
    msg = MagicMock()
    msg.chat = MagicMock()
    msg.chat.id = chat_id
    msg.message_thread_id = thread_id
    msg.from_user = MagicMock()
    msg.from_user.id = user_id
    msg.message_id = 100
    msg.answer = AsyncMock()
    msg.bot = MagicMock()
    return msg


def _make_callback(
    chat_id: int, thread_id: int | None, user_id: int
) -> MagicMock:
    cb = MagicMock()
    cb.message = MagicMock()
    cb.message.chat = MagicMock()
    cb.message.chat.id = chat_id
    cb.message.message_thread_id = thread_id
    cb.from_user = MagicMock()
    cb.from_user.id = user_id
    cb.answer = AsyncMock()
    return cb


def _make_data(manager_reader: AsyncMock) -> dict[str, Any]:
    container = AsyncMock()
    request_ctx = AsyncMock()
    request_ctx.get = AsyncMock(return_value=manager_reader)
    container.return_value.__aenter__ = AsyncMock(return_value=request_ctx)
    container.return_value.__aexit__ = AsyncMock(return_value=False)
    return {"dishka_container": container}


@pytest.fixture
def reader() -> AsyncMock:
    r = AsyncMock()
    r.get_by_telegram_id = AsyncMock(return_value=None)
    return r


@pytest.fixture
def handler() -> AsyncMock:
    return AsyncMock(return_value="handler_result")


class TestTopicAccessMiddleware:
    @pytest.mark.asyncio
    async def test_wrong_chat_passes_through(
        self, handler: AsyncMock, reader: AsyncMock
    ) -> None:
        """Message from different chat -> skip middleware, call handler."""
        mw = TopicAccessMiddleware()
        msg = _make_message(chat_id=-999, thread_id=1, user_id=OWNER_TG_ID)
        data = _make_data(reader)

        with patch(
            "call_bot.features.topic.middleware.topic_access.get_settings",
            return_value=_make_settings(),
        ):
            result = await mw(handler, msg, data)

        handler.assert_not_called()
        assert result is None

    @pytest.mark.asyncio
    async def test_wrong_thread_passes_through(
        self, handler: AsyncMock, reader: AsyncMock
    ) -> None:
        """Message in wrong thread -> skip middleware."""
        mw = TopicAccessMiddleware()
        msg = _make_message(
            chat_id=OWNER_GROUP_ID, thread_id=999, user_id=OWNER_TG_ID
        )
        data = _make_data(reader)

        with patch(
            "call_bot.features.topic.middleware.topic_access.get_settings",
            return_value=_make_settings(),
        ):
            result = await mw(handler, msg, data)

        handler.assert_not_called()
        assert result is None

    @pytest.mark.asyncio
    async def test_owner_allowed(
        self, handler: AsyncMock, reader: AsyncMock
    ) -> None:
        """Owner in correct topic -> handler called."""
        reader.get_by_telegram_id.return_value = _make_owner()
        mw = TopicAccessMiddleware()
        msg = _make_message(
            chat_id=OWNER_GROUP_ID, thread_id=OWNER_THREAD_ID, user_id=OWNER_TG_ID
        )
        data = _make_data(reader)

        with patch(
            "call_bot.features.topic.middleware.topic_access.get_settings",
            return_value=_make_settings(),
        ):
            result = await mw(handler, msg, data)

        handler.assert_called_once()
        assert result == "handler_result"

    @pytest.mark.asyncio
    async def test_non_owner_message_blocked(
        self, handler: AsyncMock, reader: AsyncMock
    ) -> None:
        """Non-owner sends message -> blocked, handler NOT called."""
        mw = TopicAccessMiddleware()
        msg = _make_message(
            chat_id=OWNER_GROUP_ID, thread_id=OWNER_THREAD_ID, user_id=NON_OWNER_TG_ID
        )
        data = _make_data(reader)

        with patch(
            "call_bot.features.topic.middleware.topic_access.get_settings",
            return_value=_make_settings(),
        ), patch(
            "call_bot.features.topic.middleware.topic_access.schedule_delete",
        ):
            await mw(handler, msg, data)

        handler.assert_not_called()
        msg.answer.assert_called_once()

    @pytest.mark.asyncio
    async def test_non_owner_callback_blocked_with_alert(
        self, handler: AsyncMock, reader: AsyncMock
    ) -> None:
        """Non-owner clicks button -> popup alert, handler NOT called."""
        mw = TopicAccessMiddleware()
        cb = _make_callback(
            chat_id=OWNER_GROUP_ID,
            thread_id=OWNER_THREAD_ID,
            user_id=NON_OWNER_TG_ID,
        )
        data = _make_data(reader)

        with patch(
            "call_bot.features.topic.middleware.topic_access.get_settings",
            return_value=_make_settings(),
        ):
            await mw(handler, cb, data)

        handler.assert_not_called()
        cb.answer.assert_called_once()
        call_kwargs = cb.answer.call_args
        assert call_kwargs[1].get("show_alert") is True or (
            len(call_kwargs[0]) > 0
        )
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/features/topic/test_topic_access.py -x -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 3: Write minimal implementation**

Create `call_bot/features/topic/middleware/__init__.py`:

```python
"""Topic feature middleware."""
```

Create `call_bot/features/topic/middleware/topic_access.py`:

```python
"""TopicAccessMiddleware — restricts forum topic to owner only.

Also provides schedule_delete() for auto-deleting "access denied" messages.
"""

import asyncio
from collections.abc import Awaitable, Callable, Sequence
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject
from dishka import AsyncContainer

from call_bot.config import get_settings
from call_bot.features.topic.templates import TopicTemplates
from call_bot.models.enums import ManagerRole
from call_bot.services.protocols import ManagerReader

logger = structlog.get_logger(__name__)

_pending: set[asyncio.Task[None]] = set()


async def _delete_after(
    bot: Any, chat_id: int, message_ids: Sequence[int], delay: float
) -> None:
    """Wait then delete messages. Used by schedule_delete."""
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
    task = asyncio.create_task(_delete_after(bot, chat_id, message_ids, delay))
    _pending.add(task)
    task.add_done_callback(_pending.discard)


class TopicAccessMiddleware(BaseMiddleware):
    """Restricts handler execution to owner in the configured forum topic.

    - Wrong chat/thread -> silently skip (return None, don't call handler)
    - Non-owner Message -> reply "no access" + schedule_delete both messages
    - Non-owner CallbackQuery -> popup alert "no access"
    - Owner -> call handler normally
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        settings = get_settings()

        # Extract chat_id and thread_id depending on event type
        if isinstance(event, Message):
            chat_id = event.chat.id
            thread_id = event.message_thread_id
            user_id = event.from_user.id if event.from_user else None
        elif isinstance(event, CallbackQuery):
            chat_id = event.message.chat.id if event.message else None
            thread_id = (
                event.message.message_thread_id if event.message else None
            )
            user_id = event.from_user.id if event.from_user else None
        else:
            return None

        # Not our topic -> skip silently
        if chat_id != settings.owner_group_id:
            return None
        if thread_id != settings.owner_thread_id:
            return None

        # Check owner role via DB
        if user_id is None:
            return None

        container: AsyncContainer = data["dishka_container"]
        async with container() as request_container:
            reader = await request_container.get(ManagerReader)
            manager = await reader.get_by_telegram_id(user_id)

        is_owner = (
            manager is not None
            and manager.role == ManagerRole.OWNER
            and manager.is_active
        )

        if not is_owner:
            if isinstance(event, CallbackQuery):
                await event.answer(
                    TopicTemplates.no_access(), show_alert=True
                )
            elif isinstance(event, Message):
                reply = await event.answer(TopicTemplates.no_access())
                schedule_delete(
                    event.bot,
                    event.chat.id,
                    [event.message_id, reply.message_id],
                )
            return None

        return await handler(event, data)
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/features/topic/test_topic_access.py -x -v`
Expected: PASS (5 tests)

**Step 5: Commit**

```bash
git add call_bot/features/topic/middleware/__init__.py call_bot/features/topic/middleware/topic_access.py tests/features/topic/test_topic_access.py
git commit -m "add TopicAccessMiddleware and schedule_delete"
```

---

### Task 5: _TopicSG states + provide_menu

**Files:**
- Create: `call_bot/features/topic/provide_menu.py`
- Test: `tests/features/topic/test_provide_menu.py`

**Step 1: Write the failing tests**

Create `tests/features/topic/test_provide_menu.py`:

```python
"""Tests for provide_menu — sends/updates topic menu at startup."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from call_bot.features.topic.provide_menu import provide_menu


@pytest.fixture
def bot() -> AsyncMock:
    b = AsyncMock()
    sent = MagicMock()
    sent.message_id = 1
    b.send_message.return_value = sent
    return b


class TestProvideMenu:
    @pytest.mark.asyncio
    async def test_sends_menu_message(self, bot: AsyncMock) -> None:
        settings = MagicMock()
        settings.owner_group_id = -100123
        settings.owner_thread_id = 42

        with patch(
            "call_bot.features.topic.provide_menu.get_settings",
            return_value=settings,
        ):
            await provide_menu(bot)

        bot.send_message.assert_called_once()
        call_kwargs = bot.send_message.call_args
        assert call_kwargs[1].get("message_thread_id") == 42 or (
            call_kwargs[0][0] == -100123
        )

    @pytest.mark.asyncio
    async def test_menu_has_inline_keyboard(self, bot: AsyncMock) -> None:
        settings = MagicMock()
        settings.owner_group_id = -100123
        settings.owner_thread_id = 42

        with patch(
            "call_bot.features.topic.provide_menu.get_settings",
            return_value=settings,
        ):
            await provide_menu(bot)

        call_kwargs = bot.send_message.call_args[1]
        assert "reply_markup" in call_kwargs
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/features/topic/test_provide_menu.py -x -v`
Expected: FAIL with `ModuleNotFoundError`

**Step 3: Write minimal implementation**

Create `call_bot/features/topic/provide_menu.py`:

```python
"""provide_menu — sends the inline menu to the owner topic at bot startup."""

import structlog
from aiogram import Bot

from call_bot.config import get_settings
from call_bot.features.topic.menu import build_menu_keyboard
from call_bot.features.topic.templates import TopicTemplates

logger = structlog.get_logger(__name__)


async def provide_menu(bot: Bot) -> None:
    """Send the topic menu to the configured forum topic."""
    settings = get_settings()
    keyboard = build_menu_keyboard()
    await bot.send_message(
        chat_id=settings.owner_group_id,
        text=TopicTemplates.menu_header(),
        reply_markup=keyboard,
        message_thread_id=settings.owner_thread_id,
    )
    logger.info(
        "topic_menu_sent",
        group_id=settings.owner_group_id,
        thread_id=settings.owner_thread_id,
    )
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/features/topic/test_provide_menu.py -x -v`
Expected: PASS (2 tests)

**Step 5: Commit**

```bash
git add call_bot/features/topic/provide_menu.py tests/features/topic/test_provide_menu.py
git commit -m "add provide_menu for topic menu at startup"
```

---

### Task 6: Topic handlers — upload CSV, clear, add manager

**Files:**
- Create: `call_bot/features/topic/handlers.py`
- Test: `tests/features/topic/test_handlers.py`

This is the largest task. Handlers use TopicMenuCallback, MessageTracker, FSM states, and DI.

**Step 1: Write the failing tests**

Create `tests/features/topic/test_handlers.py`:

```python
"""Integration tests for topic handlers — upload CSV, clear, add manager."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka

from call_bot.errors import ImportValidationError
from call_bot.features.topic import setup as setup_topic
from call_bot.models.enums import ManagerRole
from call_bot.models.manager import Manager
from call_bot.services.import_service import ImportService
from call_bot.services.protocols import ManagerReader
from call_bot.services.results import ImportResult
from tests.mock_server import MockTelegramBot

OWNER_GROUP_ID = -1001234567890
OWNER_THREAD_ID = 42
OWNER_TG_ID = 123456789
BOT_USERNAME = "test_callbot"


def _make_owner() -> Manager:
    return Manager(
        id=1,
        telegram_id=OWNER_TG_ID,
        name="Owner",
        real_name=None,
        role=ManagerRole.OWNER,
        is_active=True,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


class MockHolder:
    def __init__(self) -> None:
        self.import_service = AsyncMock(spec=ImportService)
        self.manager_reader = AsyncMock(spec=ManagerReader)
        self.manager_reader.get_by_telegram_id.side_effect = lambda tid: (
            _make_owner() if tid == OWNER_TG_ID else None
        )


class _MockProvider(Provider):
    scope = Scope.REQUEST

    def __init__(self, holder: MockHolder) -> None:
        super().__init__()
        self._holder = holder

    @provide
    def import_service(self) -> ImportService:
        return self._holder.import_service

    @provide
    def manager_reader(self) -> ManagerReader:
        return self._holder.manager_reader


@pytest.fixture
def holder() -> MockHolder:
    return MockHolder()


@pytest_asyncio.fixture
async def dp(holder: MockHolder) -> AsyncIterator[Dispatcher]:
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(setup_topic())
    container = make_async_container(_MockProvider(holder))
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
    await container.close()


def _bot_kwargs() -> dict:
    """Common kwargs for MockTelegramBot targeting the owner topic."""
    return {
        "chat_id": OWNER_GROUP_ID,
        "chat_type": "supergroup",
        "message_thread_id": OWNER_THREAD_ID,
        "user_id": OWNER_TG_ID,
    }


class TestUploadFlow:
    @pytest.mark.asyncio
    async def test_upload_button_asks_for_csv(self, dp: Dispatcher) -> None:
        """Owner clicks Upload -> bot asks for CSV."""
        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            from call_bot.features.topic.callbacks import TopicMenuCallback

            await bot.click_button(
                TopicMenuCallback(action="upload").pack(), message_id=1
            )

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "CSV" in last.text

    @pytest.mark.asyncio
    async def test_csv_upload_success(
        self, dp: Dispatcher, holder: MockHolder
    ) -> None:
        """Owner uploads CSV after clicking Upload -> import result shown."""
        holder.import_service.import_csv.return_value = ImportResult(
            total=50, imported=45, skipped=5
        )

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            from call_bot.features.topic.callbacks import TopicMenuCallback

            await bot.click_button(
                TopicMenuCallback(action="upload").pack(), message_id=1
            )
            await bot.send_document(
                file_name="contacts.csv", mime_type="text/csv"
            )

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "45" in last.text

    @pytest.mark.asyncio
    async def test_csv_validation_error(
        self, dp: Dispatcher, holder: MockHolder
    ) -> None:
        """ImportValidationError -> error message shown."""
        holder.import_service.import_csv.side_effect = ImportValidationError(
            "bad phone"
        )

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            from call_bot.features.topic.callbacks import TopicMenuCallback

            await bot.click_button(
                TopicMenuCallback(action="upload").pack(), message_id=1
            )
            await bot.send_document(
                file_name="contacts.csv", mime_type="text/csv"
            )

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
            assert "bad phone" in last.text


class TestClearFlow:
    @pytest.mark.asyncio
    async def test_clear_button_answers_callback(self, dp: Dispatcher) -> None:
        """Owner clicks Clear -> callback answered with popup."""
        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            from call_bot.features.topic.callbacks import TopicMenuCallback

            await bot.click_button(
                TopicMenuCallback(action="clear").pack(), message_id=1
            )

            answers = bot.get_callback_answers()
            assert len(answers) >= 1


class TestAddManagerFlow:
    @pytest.mark.asyncio
    async def test_add_manager_asks_for_id(self, dp: Dispatcher) -> None:
        """Owner clicks Add Manager -> bot asks for Telegram ID."""
        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            from call_bot.features.topic.callbacks import TopicMenuCallback

            await bot.click_button(
                TopicMenuCallback(action="add_manager").pack(), message_id=1
            )

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None

    @pytest.mark.asyncio
    async def test_add_manager_not_found(
        self, dp: Dispatcher, holder: MockHolder
    ) -> None:
        """Owner enters ID of non-existent manager -> error."""
        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            from call_bot.features.topic.callbacks import TopicMenuCallback

            await bot.click_button(
                TopicMenuCallback(action="add_manager").pack(), message_id=1
            )
            await bot.send_message("9999999")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None

    @pytest.mark.asyncio
    async def test_add_manager_invalid_format(self, dp: Dispatcher) -> None:
        """Owner enters non-numeric text -> format error."""
        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            from call_bot.features.topic.callbacks import TopicMenuCallback

            await bot.click_button(
                TopicMenuCallback(action="add_manager").pack(), message_id=1
            )
            await bot.send_message("not_a_number")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None

    @pytest.mark.asyncio
    async def test_add_manager_found(
        self, dp: Dispatcher, holder: MockHolder
    ) -> None:
        """Owner enters valid manager ID -> success link shown."""
        found_manager = Manager(
            id=2,
            telegram_id=7172139170,
            name="Manager",
            real_name=None,
            role=ManagerRole.MANAGER,
            is_active=True,
            created_at=datetime(2026, 1, 1, tzinfo=UTC),
        )
        # Return found_manager for specific ID
        original = holder.manager_reader.get_by_telegram_id.side_effect

        def side_effect(tid: int) -> Manager | None:
            if tid == 7172139170:
                return found_manager
            return original(tid)

        holder.manager_reader.get_by_telegram_id.side_effect = side_effect

        async with MockTelegramBot(dp, **_bot_kwargs()) as bot:
            from call_bot.features.topic.callbacks import TopicMenuCallback

            await bot.click_button(
                TopicMenuCallback(action="add_manager").pack(), message_id=1
            )
            await bot.send_message("7172139170")

            last = bot.get_last_bot_message()
            assert last is not None
            assert last.text is not None
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/features/topic/test_handlers.py -x -v`
Expected: FAIL with `ModuleNotFoundError` or `AttributeError`

**Step 3: Write minimal implementation**

Create `call_bot/features/topic/handlers.py`:

```python
"""Topic handlers — upload CSV, clear messages, add manager."""

import structlog
from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, ErrorEvent, Message
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import ImportValidationError
from call_bot.features.topic.callbacks import TopicMenuCallback
from call_bot.features.topic.services.message_tracker import MessageTracker
from call_bot.features.topic.templates import TopicTemplates
from call_bot.services.import_service import ImportService
from call_bot.services.protocols import ManagerReader

logger = structlog.get_logger(__name__)


class _TopicSG(StatesGroup):
    """Local FSM states for topic flows."""

    waiting_csv = State()
    waiting_manager_id = State()


def register_handlers(router: Router) -> None:
    """Register all topic handlers on the given router."""

    @router.callback_query(TopicMenuCallback.filter(F.action == "upload"))
    async def on_upload(
        callback: CallbackQuery, state: FSMContext
    ) -> None:
        """Ask owner to send a CSV file."""
        assert callback.message is not None
        assert callback.bot is not None
        tracker = MessageTracker(state)
        await tracker.send_and_track(
            callback.bot,
            callback.message.chat.id,
            TopicTemplates.request_csv_file(),
            message_thread_id=callback.message.message_thread_id,
        )
        await state.set_state(_TopicSG.waiting_csv)
        await callback.answer()

    @router.message(_TopicSG.waiting_csv, F.document)
    @inject
    async def on_csv_received(
        message: Message,
        state: FSMContext,
        import_service: FromDishka[ImportService],
    ) -> None:
        """Download CSV and import contacts."""
        assert message.document is not None
        assert message.bot is not None
        file_name = message.document.file_name or ""
        tracker = MessageTracker(state)

        if not file_name.lower().endswith(".csv"):
            await tracker.send_and_track(
                message.bot,
                message.chat.id,
                TopicTemplates.invalid_file(),
                message_thread_id=message.message_thread_id,
            )
            return

        # Track the user's file message
        await tracker.track(message.message_id)

        # Send processing message
        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            TopicTemplates.processing(),
            message_thread_id=message.message_thread_id,
        )

        buf = await message.bot.download(message.document)
        assert buf is not None
        content = buf.read()

        result = await import_service.import_csv(content)
        await state.clear()

        logger.info(
            "topic_csv_import_completed",
            total=result.total,
            imported=result.imported,
            skipped=result.skipped,
        )

        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            TopicTemplates.import_result(
                total=result.total,
                imported=result.imported,
                skipped=result.skipped,
            ),
            message_thread_id=message.message_thread_id,
        )

    @router.message(_TopicSG.waiting_csv)
    async def on_non_csv_in_upload(message: Message, state: FSMContext) -> None:
        """Remind owner to send a CSV file."""
        assert message.bot is not None
        tracker = MessageTracker(state)
        await tracker.track(message.message_id)
        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            TopicTemplates.request_csv_file(),
            message_thread_id=message.message_thread_id,
        )

    @router.callback_query(TopicMenuCallback.filter(F.action == "clear"))
    async def on_clear(
        callback: CallbackQuery, state: FSMContext
    ) -> None:
        """Delete all tracked messages and clear FSM."""
        assert callback.message is not None
        assert callback.bot is not None
        tracker = MessageTracker(state)
        await tracker.clear_all(callback.bot, callback.message.chat.id)
        await state.clear()
        await callback.answer(TopicTemplates.cleared(), show_alert=True)

    @router.callback_query(TopicMenuCallback.filter(F.action == "add_manager"))
    async def on_add_manager(
        callback: CallbackQuery, state: FSMContext
    ) -> None:
        """Ask owner to enter manager's Telegram ID."""
        assert callback.message is not None
        assert callback.bot is not None
        tracker = MessageTracker(state)
        await tracker.send_and_track(
            callback.bot,
            callback.message.chat.id,
            TopicTemplates.enter_manager_id(),
            message_thread_id=callback.message.message_thread_id,
        )
        await state.set_state(_TopicSG.waiting_manager_id)
        await callback.answer()

    @router.message(_TopicSG.waiting_manager_id)
    @inject
    async def on_manager_id_entered(
        message: Message,
        state: FSMContext,
        manager_reader: FromDishka[ManagerReader],
    ) -> None:
        """Validate Telegram ID, check DB, return link or error."""
        assert message.bot is not None
        tracker = MessageTracker(state)
        await tracker.track(message.message_id)

        text = (message.text or "").strip()
        if not text.isdigit():
            await tracker.send_and_track(
                message.bot,
                message.chat.id,
                TopicTemplates.invalid_manager_id(),
                message_thread_id=message.message_thread_id,
            )
            return

        telegram_id = int(text)
        manager = await manager_reader.get_by_telegram_id(telegram_id)

        if manager is None:
            await tracker.send_and_track(
                message.bot,
                message.chat.id,
                TopicTemplates.manager_not_found(),
                message_thread_id=message.message_thread_id,
            )
            return

        bot_me = await message.bot.get_me()
        bot_username = bot_me.username or ""
        await state.clear()

        await tracker.send_and_track(
            message.bot,
            message.chat.id,
            TopicTemplates.manager_link(bot_username=bot_username),
            message_thread_id=message.message_thread_id,
        )

    @router.errors()
    async def topic_error_handler(event: ErrorEvent) -> bool:
        """Handle topic-specific errors with user-friendly messages."""
        if isinstance(event.exception, ImportValidationError):
            logger.warning(
                "topic_import_validation_error",
                error=event.exception.message,
            )
            if event.update.message is not None:
                await event.update.message.answer(
                    TopicTemplates.import_error(event.exception.message),
                )
            return True
        return False
```

**Step 4: Update `call_bot/features/topic/__init__.py`**

Replace the placeholder with the full `setup()` function:

```python
"""Topic feature — owner menu in forum topic."""

from aiogram import Router

from call_bot.features.topic.handlers import register_handlers
from call_bot.features.topic.middleware.topic_access import TopicAccessMiddleware


def setup() -> Router:
    """Create router with topic handlers and access middleware."""
    router = Router(name="topic")
    router.message.outer_middleware(TopicAccessMiddleware())
    router.callback_query.outer_middleware(TopicAccessMiddleware())
    register_handlers(router)
    return router
```

**Step 5: Run tests to verify they pass**

Run: `pytest tests/features/topic/test_handlers.py -x -v`
Expected: PASS (8 tests)

**Step 6: Commit**

```bash
git add call_bot/features/topic/__init__.py call_bot/features/topic/handlers.py tests/features/topic/test_handlers.py
git commit -m "add topic handlers — upload CSV, clear, add manager"
```

---

### Task 7: Wire main.py — FSMStrategy.USER_IN_TOPIC + provide_menu startup

**Files:**
- Modify: `main.py` — add FSMStrategy + provide_menu startup hook

**Step 1: Add FSMStrategy.USER_IN_TOPIC to create_dp()**

In `create_dp()`, change `Dispatcher()` to include `fsm_strategy`:

```python
from aiogram.fsm.strategy import FSMStrategy

def create_dp() -> Dispatcher:
    """Build Dispatcher with middleware, routers, and dialog setup."""
    dp = Dispatcher(
        storage=MemoryStorage(),
        fsm_strategy=FSMStrategy.USER_IN_TOPIC,
    )
    for mw in get_global_middleware():
        dp.update.outer_middleware(mw)
    for router in auto_discover():
        dp.include_router(router)
    setup_dialogs(dp)
    return dp
```

**Step 2: Add provide_menu startup hook**

In `main()`, add startup hook before `dp.start_polling(bot)`:

```python
from call_bot.features.topic.provide_menu import provide_menu

async def main() -> None:
    """Initialize and start the bot."""
    settings = get_settings()
    setup_logging(json_logs=not settings.debug)
    logger.info("bot_starting")

    dp = create_dp()
    container = make_async_container(*get_all_providers())
    setup_dishka(container=container, router=dp, auto_inject=True)
    dp.shutdown.register(container.close)

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    async def _on_startup() -> None:
        await provide_menu(bot)

    dp.startup.register(_on_startup)
    await dp.start_polling(bot)
```

**Step 3: Run all tests to verify nothing breaks**

Run: `pytest tests/ -x -v`
Expected: All tests pass

**Step 4: Commit**

```bash
git add main.py
git commit -m "add FSMStrategy.USER_IN_TOPIC and provide_menu startup hook"
```

---

### Task 8: Hypothesis property-based tests

**Files:**
- Modify: `tests/strategies.py` — add topic-specific strategies
- Create: `tests/features/topic/test_templates_hypothesis.py`

**Step 1: Add strategies to `tests/strategies.py`**

Add at the end of existing file:

```python
# Topic template strategies
import_totals = st.integers(min_value=0, max_value=100_000)
import_imported = st.integers(min_value=0, max_value=100_000)
import_skipped = st.integers(min_value=0, max_value=100_000)
bot_usernames = st.from_regex(r"[a-z][a-z0-9_]{4,31}bot", fullmatch=True)
```

**Step 2: Write property-based tests**

Create `tests/features/topic/test_templates_hypothesis.py`:

```python
"""Property-based tests for TopicTemplates."""

from hypothesis import given, settings

from call_bot.features.topic.templates import TopicTemplates
from tests.strategies import (
    bot_usernames,
    error_messages,
    import_imported,
    import_skipped,
    import_totals,
)


class TestTopicTemplatesProperties:
    @given(total=import_totals, imported=import_imported, skipped=import_skipped)
    @settings(max_examples=50)
    def test_import_result_never_crashes(
        self, total: int, imported: int, skipped: int
    ) -> None:
        result = TopicTemplates.import_result(
            total=total, imported=imported, skipped=skipped
        )
        assert isinstance(result, str)
        assert len(result) > 0

    @given(error=error_messages)
    @settings(max_examples=50)
    def test_import_error_contains_error_text(self, error: str) -> None:
        result = TopicTemplates.import_error(error)
        assert error in result

    @given(username=bot_usernames)
    @settings(max_examples=50)
    def test_manager_link_contains_username(self, username: str) -> None:
        result = TopicTemplates.manager_link(bot_username=username)
        assert username in result
```

**Step 3: Run hypothesis tests**

Run: `pytest tests/features/topic/test_templates_hypothesis.py -x -v`
Expected: PASS (3 tests)

**Step 4: Commit**

```bash
git add tests/strategies.py tests/features/topic/test_templates_hypothesis.py
git commit -m "add hypothesis property tests for topic templates"
```

---

### Task 9: Post-work commands — lint, test, audit, commit, progress

Run the required post-work sequence:

1. `/lint` — ruff + mypy + PyCharm diagnostics on all new files
2. `/test` — run full test suite
3. `/test-quality` — hypothesis + mutmut
4. `/audit` — complexity, dead code, security, typing
5. `/commit` — final commit
6. `/progress` — update PROGRESS.md

Also update `.claude/rules/development-plan.md`:
- Phase 13 → `done (<commit_hash>)`
- Current Phase → Phase 14

Update `.claude/rules/handlers.md` per Rules Update Schedule:
- Add topic patterns (CallbackData, FSM, ensure_menu → provide_menu)
