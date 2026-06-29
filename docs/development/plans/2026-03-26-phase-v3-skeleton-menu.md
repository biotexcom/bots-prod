# Phase V3: Skeleton + Menu + Bot Description — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create visa_bot Dishka providers for all 7 repos, feature skeleton with TopicAccessMiddleware + ContentFilterMiddleware, menu with 3 buttons, clear handler, combined bot description, and wire everything in main.py. Extract shared code (templates, provide_menu, clear_handler) into libs.

**Architecture:** Mirrors `call_bot/features/topic/` pattern. Shared code extracted to libs to avoid duplication. Layered: handlers → (services, later) → repos. Providers auto-discovered via `pkgutil`. TopicAccessMiddleware filters by visa topic `group_id` + `thread_id`, allows `ManagerRole.OWNER` only. ContentFilterMiddleware blocks all messages (no FSM rules in V3). Menu is persistent inline message in forum topic.

**Tech Stack:** aiogram 3.x, Dishka DI, structlog, pytest + MockTelegramBot, pytest-asyncio auto mode

**Key decisions:**
- Shared middleware/handler texts (`no_access`, `use_menu_buttons`, `cleared`) → `libs/templates/topic.py`
- Shared bot description (`Bitoexcom Bot`) → `libs/templates/bot_description.py`
- Shared `provide_menu()` → `libs/common/provide_menu.py` (parameterized, replaces per-domain copies)
- Shared `create_clear_router()` → `libs/common/clear_handler.py` (parameterized, replaces per-domain copies)
- `VisaMenuAction(StrEnum)` in callbacks.py — single source of truth for action names
- call_bot topic templates → Russian only (remove uz translations)
- `setup_bot_info()` → called from `main.py` (not from feature startup)

---

## File Structure

### New Files (libs — shared)
```
libs/
├── templates/
│   ├── __init__.py                            ← package marker
│   ├── topic.py                               ← TopicTemplates (no_access, use_menu_buttons, cleared)
│   └── bot_description.py                     ← BotDescriptionTemplates (name, description, short)
└── common/
    ├── provide_menu.py                        ← provide_menu(bot, group_id, thread_id, header, keyboard, log_prefix)
    └── clear_handler.py                       ← create_clear_router(name, callback_cls, action_value, log_event)
```

### New Files (visa_bot)
```
visa_bot/
├── providers/
│   ├── __init__.py                          ← get_all_providers() auto-discovery
│   ├── girl.py                              ← GirlProvider (REQUEST: GirlRepo → 3 protocols)
│   ├── passport.py                          ← PassportProvider (REQUEST: PassportRepo → 4 protocols)
│   ├── stay.py                              ← StayProvider (REQUEST: StayRepo → 2 protocols)
│   ├── extension.py                         ← ExtensionProvider (REQUEST: ExtensionRepo → 2 protocols)
│   ├── program.py                           ← ProgramProvider (REQUEST: ProgramRepo → 3 protocols)
│   ├── blacklist.py                         ← BlacklistProvider (REQUEST: BlacklistRepo → 2 protocols)
│   └── post_birth.py                        ← PostBirthProvider (REQUEST: PostBirthRepo → 2 protocols)
└── features/
    ├── __init__.py                          ← auto_discover() → list[Router]
    └── topic/
        ├── __init__.py                      ← setup() → Router + middleware + lifecycle
        ├── callbacks.py                     ← VisaMenuAction(StrEnum) + VisaTopicMenuCallback(prefix="visa_menu")
        ├── states.py                        ← VisaTopicSG (empty for V3)
        ├── menu.py                          ← build_menu_keyboard(), MENU_ITEMS
        ├── templates/
        │   ├── __init__.py                  ← re-exports MenuTemplates
        │   └── menu.py                      ← MenuTemplates (header, btn_add_girl, btn_girl_list, btn_clear)
        └── handlers/
            └── __init__.py                  ← register_all(router) — includes clear via libs
```

### Modified Files
```
main.py                                      ← add visa providers + features + bot description
call_bot/features/topic/__init__.py          ← remove setup_bot_info, use TopicTemplates + libs provide_menu
call_bot/features/topic/templates/menu.py    ← remove no_access/use_menu_buttons (→ libs), remove uz translations
call_bot/features/topic/handlers/clear.py    ← DELETE (→ libs/common/clear_handler.py)
call_bot/features/topic/handlers/__init__.py ← use create_clear_router from libs
call_bot/features/topic/provide_menu.py      ← DELETE (→ libs/common/provide_menu.py)
call_bot/templates/bot_description.py        ← DELETE (→ libs/templates/bot_description.py)
.claude/rules/project-structure.md           ← add visa_bot + libs/templates/ sections
```

### Test Files
```
tests/libs/common/
    test_provide_menu.py                     ← provide_menu tests (moved from call_bot)
    test_clear_handler.py                    ← clear handler tests (moved from call_bot)
tests/libs/templates/
    test_topic_templates.py                  ← TopicTemplates + BotDescriptionTemplates tests
tests/visa_bot/
    features/topic/
        conftest.py                          ← VisaMockHolder, dp, visa_bot_kwargs fixtures
        test_templates.py                    ← MenuTemplates tests
        test_menu.py                         ← keyboard structure tests
        test_setup.py                        ← setup() Router + middleware + auto_discover
    providers/
        test_providers.py                    ← protocol compliance (isinstance checks)
```

---

## Task 1: Shared libs — Templates + provide_menu + clear_handler

**Files:**
- Create: `libs/templates/__init__.py`
- Create: `libs/templates/topic.py`
- Create: `libs/templates/bot_description.py`
- Create: `libs/common/provide_menu.py` (new generic version)
- Create: `libs/common/clear_handler.py`
- Test: `tests/libs/templates/test_topic_templates.py`
- Test: `tests/libs/common/test_provide_menu.py`
- Test: `tests/libs/common/test_clear_handler.py`

- [ ] **Step 1: Write tests for shared templates**

```python
# tests/libs/templates/test_topic_templates.py
"""Tests for shared topic + bot description templates."""

from libs.templates.bot_description import BotDescriptionTemplates
from libs.templates.topic import TopicTemplates


class TestTopicTemplates:
    def test_no_access_returns_string(self) -> None:
        assert isinstance(TopicTemplates.no_access(), str)

    def test_use_menu_buttons_returns_string(self) -> None:
        assert isinstance(TopicTemplates.use_menu_buttons(), str)

    def test_cleared_returns_string(self) -> None:
        assert isinstance(TopicTemplates.cleared(), str)


class TestBotDescriptionTemplates:
    def test_bot_name(self) -> None:
        result = BotDescriptionTemplates.bot_name()
        assert isinstance(result, str)
        assert "Bitoexcom" in result

    def test_description_ru(self) -> None:
        result = BotDescriptionTemplates.description_ru()
        assert isinstance(result, str)
        assert "Biotexcom" in result

    def test_short_description_ru(self) -> None:
        result = BotDescriptionTemplates.short_description_ru()
        assert isinstance(result, str)
        assert "Biotexcom" in result
```

- [ ] **Step 2: Write tests for provide_menu**

```python
# tests/libs/common/test_provide_menu.py
"""Tests for shared provide_menu."""

from unittest.mock import AsyncMock

from aiogram.types import InlineKeyboardMarkup

from libs.common.provide_menu import provide_menu


class TestProvideMenu:
    async def test_sends_message_with_correct_params(self) -> None:
        mock_bot = AsyncMock()
        mock_bot.send_message.return_value = AsyncMock(message_id=42)
        keyboard = InlineKeyboardMarkup(inline_keyboard=[])
        result = await provide_menu(
            mock_bot,
            group_id=-100123,
            thread_id=7,
            header="Test header",
            keyboard=keyboard,
            log_prefix="test",
        )
        assert result == 42
        mock_bot.send_message.assert_called_once()
        kw = mock_bot.send_message.call_args.kwargs
        assert kw["chat_id"] == -100123
        assert kw["message_thread_id"] == 7
        assert kw["text"] == "Test header"

    async def test_returns_none_when_group_not_configured(self) -> None:
        mock_bot = AsyncMock()
        result = await provide_menu(
            mock_bot,
            group_id=None,
            thread_id=None,
            header="Test",
            keyboard=InlineKeyboardMarkup(inline_keyboard=[]),
            log_prefix="test",
        )
        assert result is None
        mock_bot.send_message.assert_not_called()
```

- [ ] **Step 3: Write test for clear_handler**

```python
# tests/libs/common/test_clear_handler.py
"""Tests for shared create_clear_router."""

from collections.abc import AsyncIterator

import pytest_asyncio
from aiogram import Dispatcher, Router
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.storage.memory import MemoryStorage

from libs.common.clear_handler import create_clear_router
from tests.mock_server import MockTelegramBot


class _TestCallback(CallbackData, prefix="test_menu"):
    action: str


@pytest_asyncio.fixture
async def dp() -> AsyncIterator[Dispatcher]:
    dp = Dispatcher(storage=MemoryStorage())
    parent = Router(name="test_parent")
    parent.include_router(
        create_clear_router(
            name="test_clear",
            callback_cls=_TestCallback,
            action_value="clear",
            log_event="test_cleared",
        )
    )
    dp.include_router(parent)
    yield dp


class TestClearHandler:
    async def test_clear_answers_callback(self, dp: Dispatcher) -> None:
        async with MockTelegramBot(dp) as bot:
            cb_data = _TestCallback(action="clear").pack()
            await bot.click_button(cb_data, message_id=1)
            answers = bot.get_callback_answers()
            assert len(answers) >= 1

    async def test_clear_shows_alert(self, dp: Dispatcher) -> None:
        async with MockTelegramBot(dp) as bot:
            cb_data = _TestCallback(action="clear").pack()
            await bot.click_button(cb_data, message_id=1)
            answers = bot.get_callback_answers()
            assert answers[-1].data.get("show_alert") is True
```

- [ ] **Step 4: Run tests to verify they fail**

Run: `pytest tests/libs/templates/test_topic_templates.py tests/libs/common/test_provide_menu.py tests/libs/common/test_clear_handler.py -v`
Expected: FAIL (modules don't exist yet)

- [ ] **Step 5: Create libs/templates/__init__.py**

```python
# libs/templates/__init__.py
```

- [ ] **Step 6: Create libs/templates/topic.py**

```python
# libs/templates/topic.py
"""Shared topic templates — middleware texts + common handlers."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class TopicTemplates:
    """Texts shared between all topic features (call_bot + visa_bot)."""

    @staticmethod
    def no_access() -> str:
        return _t(ru="⛔ Нет доступа к этому топику")

    @staticmethod
    def use_menu_buttons() -> str:
        return _t(ru="👆 Используйте кнопки меню")

    @staticmethod
    def cleared() -> str:
        return _t(ru="🗑 Сообщения удалены")
```

- [ ] **Step 7: Create libs/templates/bot_description.py**

```python
# libs/templates/bot_description.py
"""Bot description — shared, set once at startup from main.py."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BotDescriptionTemplates:
    """Texts for set_my_description — whole bot, not domain-specific."""

    @staticmethod
    def bot_name() -> str:
        return "Bitoexcom Bot"

    @staticmethod
    def description_ru() -> str:
        return (
            "🏥 Добро пожаловать в Biotexcom!\n\n"
            "Репродуктивная клиника Biotexcom рада приветствовать вас.\n"
            "Для начала работы нажмите кнопку «Старт» "
            "и следуйте инструкциям бота."
        )

    @staticmethod
    def short_description_ru() -> str:
        return "Biotexcom — внутренний бот компании"
```

- [ ] **Step 8: Create libs/common/provide_menu.py**

```python
# libs/common/provide_menu.py
"""Send persistent menu message to a forum topic at startup."""

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup

logger = structlog.get_logger(__name__)


async def provide_menu(
    bot: Bot,
    *,
    group_id: int | None,
    thread_id: int | None,
    header: str,
    keyboard: InlineKeyboardMarkup,
    log_prefix: str,
) -> int | None:
    """Send menu to forum topic. Returns sent message_id or None if not configured."""
    if group_id is None or thread_id is None:
        logger.info(f"{log_prefix}_topic_menu_skipped", reason="topic not configured")
        return None
    sent = await bot.send_message(
        chat_id=group_id,
        text=header,
        reply_markup=keyboard,
        message_thread_id=thread_id,
    )
    logger.info(
        f"{log_prefix}_topic_menu_sent",
        group_id=group_id,
        thread_id=thread_id,
        message_id=sent.message_id,
    )
    return sent.message_id
```

- [ ] **Step 9: Create libs/common/clear_handler.py**

```python
# libs/common/clear_handler.py
"""Shared clear handler — reusable sub-router for any topic feature."""

import structlog
from aiogram import F, Router
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from libs.common.message_tracker import FSMMessageTracker
from libs.templates.topic import TopicTemplates

logger = structlog.get_logger(__name__)


def create_clear_router(
    *,
    name: str,
    callback_cls: type[CallbackData],
    action_value: str,
    log_event: str,
) -> Router:
    """Create a clear sub-router that deletes tracked messages and resets FSM."""
    router = Router(name=name)

    @router.callback_query(callback_cls.filter(F.action == action_value))
    async def on_clear(callback: CallbackQuery, state: FSMContext) -> None:
        """Delete all tracked messages and clear FSM."""
        msg = callback.message
        assert isinstance(msg, Message)
        assert callback.bot is not None
        tracker = FSMMessageTracker(state)
        await tracker.clear_all(callback.bot, msg.chat.id)
        await state.clear()
        logger.info(log_event, chat_id=msg.chat.id)
        await callback.answer(TopicTemplates.cleared(), show_alert=True)

    return router
```

- [ ] **Step 10: Run tests**

Run: `pytest tests/libs/templates/test_topic_templates.py tests/libs/common/test_provide_menu.py tests/libs/common/test_clear_handler.py -v`
Expected: All PASS

- [ ] **Step 11: Commit**

```bash
git add libs/templates/ libs/common/provide_menu.py libs/common/clear_handler.py \
       tests/libs/templates/ tests/libs/common/test_provide_menu.py tests/libs/common/test_clear_handler.py
git commit -m "feat(libs): extract shared topic templates, provide_menu, clear_handler"
```

---

## Task 2: Update call_bot — use shared libs, Russian-only templates

**Files:**
- Modify: `call_bot/features/topic/__init__.py` — use TopicTemplates, libs provide_menu, remove setup_bot_info
- Modify: `call_bot/features/topic/templates/menu.py` — remove no_access/use_menu_buttons, remove uz
- Delete: `call_bot/features/topic/handlers/clear.py` — replaced by libs
- Modify: `call_bot/features/topic/handlers/__init__.py` — use create_clear_router from libs
- Delete: `call_bot/features/topic/provide_menu.py` — replaced by libs
- Delete: `call_bot/templates/bot_description.py` — replaced by libs

- [ ] **Step 1: Update call_bot/features/topic/templates/menu.py — Russian only, remove shared texts**

Remove `no_access()` and `use_menu_buttons()` (now in libs). Remove all `uz=` translations:

```python
@dataclass(frozen=True, slots=True)
class MenuTemplates:
    """Menu header and buttons — call_bot topic."""

    @staticmethod
    def menu_header() -> str:
        return _t(ru="Панель управления")

    @staticmethod
    def btn_upload() -> str:
        return _t(ru="📤 Загрузить CSV")

    @staticmethod
    def btn_clear() -> str:
        return _t(ru="🗑 Очистить")

    @staticmethod
    def btn_add_manager() -> str:
        return _t(ru="➕ Добавить менеджера")

    @staticmethod
    def btn_managers() -> str:
        return _t(ru="👥 Менеджеры")
```

- [ ] **Step 2: Remove all uz translations from other call_bot topic templates**

Files: `upload.py`, `get_id.py`, `get_passport.py`, `get_pseudonym.py`, `get_email.py`, `get_password.py`, `trainee_list.py`, `get_sip.py`.
In each file: `_t(ru="...", uz="...")` → `_t(ru="...")`.

- [ ] **Step 3: Delete call_bot/features/topic/provide_menu.py**

- [ ] **Step 4: Delete call_bot/features/topic/handlers/clear.py**

- [ ] **Step 5: Delete call_bot/templates/bot_description.py**

- [ ] **Step 6: Update call_bot/features/topic/handlers/__init__.py — use libs clear**

```python
from libs.common.clear_handler import create_clear_router
from call_bot.features.topic.callbacks import TopicMenuCallback

def register_all(router: Router) -> None:
    router.include_router(upload_router)
    router.include_router(
        create_clear_router(
            name="call_topic_clear",
            callback_cls=TopicMenuCallback,
            action_value="clear",
            log_event="call_messages_cleared",
        )
    )
    router.include_router(add_trainee.create_router())
    router.include_router(trainee_list_router)
```

- [ ] **Step 7: Update call_bot/features/topic/__init__.py**

- Remove imports: `CallBotDescriptionTemplates`, `setup_bot_info`, old `provide_menu`
- Add imports: `TopicTemplates` from libs, `provide_menu` from libs
- Replace `MenuTemplates.no_access` → `TopicTemplates.no_access`
- Replace `MenuTemplates.use_menu_buttons()` → `TopicTemplates.use_menu_buttons()`
- Replace `provide_menu(bot)` → `provide_menu(bot, group_id=..., thread_id=..., header=MenuTemplates.menu_header(), keyboard=build_menu_keyboard(), log_prefix="call")`
- Remove `setup_bot_info` from on_startup

- [ ] **Step 8: Run all existing call_bot tests**

Run: `pytest tests/call_bot/ -v --timeout=30`
Expected: All PASS (behavior unchanged, only imports moved)

- [ ] **Step 9: Commit**

```bash
git add call_bot/ tests/call_bot/
git commit -m "refactor(call_bot): use shared libs for templates, provide_menu, clear_handler; Russian-only topic templates"
```

---

## Task 3: Visa_bot — Callbacks + States + Templates

**Files:**
- Create: `visa_bot/features/topic/callbacks.py`
- Create: `visa_bot/features/topic/states.py`
- Create: `visa_bot/features/topic/templates/__init__.py`
- Create: `visa_bot/features/topic/templates/menu.py`
- Create: `visa_bot/features/__init__.py`
- Create: `visa_bot/features/topic/__init__.py` (placeholder)
- Test: `tests/visa_bot/features/topic/test_templates.py`

- [ ] **Step 1: Write tests**

```python
# tests/visa_bot/features/topic/test_templates.py
"""Tests for visa_bot topic templates and callbacks."""

from visa_bot.features.topic.callbacks import VisaMenuAction, VisaTopicMenuCallback
from visa_bot.features.topic.states import VisaTopicSG
from visa_bot.features.topic.templates import MenuTemplates


class TestMenuTemplates:
    def test_header_returns_string(self) -> None:
        result = MenuTemplates.header()
        assert isinstance(result, str)
        assert "VISA" in result

    def test_btn_add_girl(self) -> None:
        assert "➕" in MenuTemplates.btn_add_girl()

    def test_btn_girl_list(self) -> None:
        assert "📋" in MenuTemplates.btn_girl_list()

    def test_btn_clear(self) -> None:
        assert "🧹" in MenuTemplates.btn_clear()


class TestCallbacks:
    def test_callback_prefix(self) -> None:
        cb = VisaTopicMenuCallback(action=VisaMenuAction.CLEAR)
        assert cb.pack().startswith("visa_menu:")

    def test_callback_unpack(self) -> None:
        cb = VisaTopicMenuCallback(action=VisaMenuAction.ADD_GIRL)
        unpacked = VisaTopicMenuCallback.unpack(cb.pack())
        assert unpacked.action == VisaMenuAction.ADD_GIRL

    def test_enum_has_all_actions(self) -> None:
        assert len(VisaMenuAction) == 3
        assert set(VisaMenuAction) == {"add_girl", "girl_list", "clear"}


class TestStates:
    def test_states_group_exists(self) -> None:
        assert hasattr(VisaTopicSG, "__all_states__")
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/visa_bot/features/topic/test_templates.py -v`
Expected: FAIL

- [ ] **Step 3: Create callbacks.py**

```python
# visa_bot/features/topic/callbacks.py
"""Callback data for visa_bot topic menu."""

from enum import StrEnum

from aiogram.filters.callback_data import CallbackData


class VisaMenuAction(StrEnum):
    """All visa topic menu actions — single source of truth."""

    ADD_GIRL = "add_girl"
    GIRL_LIST = "girl_list"
    CLEAR = "clear"


class VisaTopicMenuCallback(CallbackData, prefix="visa_menu"):
    """Inline button callback for visa topic menu actions."""

    action: str
```

- [ ] **Step 4: Create states.py**

```python
# visa_bot/features/topic/states.py
"""FSM states for visa_bot topic handlers."""

from aiogram.fsm.state import StatesGroup


class VisaTopicSG(StatesGroup):
    """Visa topic FSM states — populated in later phases."""
```

- [ ] **Step 5: Create templates/menu.py**

```python
# visa_bot/features/topic/templates/menu.py
"""Menu templates — header and button texts."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class MenuTemplates:
    """Visa topic menu UI texts."""

    @staticmethod
    def header() -> str:
        return _t(ru="VISA Bot — Панель управления\n\nВыберите действие:")

    @staticmethod
    def btn_add_girl() -> str:
        return _t(ru="➕ Добавить девушку")

    @staticmethod
    def btn_girl_list() -> str:
        return _t(ru="📋 Список")

    @staticmethod
    def btn_clear() -> str:
        return _t(ru="🧹 Очистить")
```

- [ ] **Step 6: Create templates/__init__.py**

```python
# visa_bot/features/topic/templates/__init__.py
"""Re-exports for visa topic templates."""

from visa_bot.features.topic.templates.menu import MenuTemplates

__all__ = ["MenuTemplates"]
```

- [ ] **Step 7: Create package markers**

`visa_bot/features/__init__.py` — placeholder (auto_discover added in Task 5).
`visa_bot/features/topic/__init__.py` — placeholder (setup() added in Task 5).

- [ ] **Step 8: Run tests**

Run: `pytest tests/visa_bot/features/topic/test_templates.py -v`
Expected: All PASS

- [ ] **Step 9: Commit**

```bash
git add visa_bot/features/ tests/visa_bot/features/topic/test_templates.py
git commit -m "feat(visa): add topic callbacks, states, menu templates"
```

---

## Task 4: Visa_bot — Menu keyboard

**Files:**
- Create: `visa_bot/features/topic/menu.py`
- Test: `tests/visa_bot/features/topic/test_menu.py`

- [ ] **Step 1: Write tests**

```python
# tests/visa_bot/features/topic/test_menu.py
"""Tests for visa menu keyboard."""

from visa_bot.features.topic.callbacks import VisaMenuAction, VisaTopicMenuCallback
from visa_bot.features.topic.menu import MENU_ITEMS, build_menu_keyboard


class TestMenuKeyboard:
    def test_menu_items_count(self) -> None:
        assert len(MENU_ITEMS) == 3

    def test_menu_item_actions(self) -> None:
        actions = [item.action for item in MENU_ITEMS]
        assert actions == [VisaMenuAction.ADD_GIRL, VisaMenuAction.GIRL_LIST, VisaMenuAction.CLEAR]

    def test_keyboard_has_3_rows(self) -> None:
        keyboard = build_menu_keyboard()
        assert len(keyboard.inline_keyboard) == 3

    def test_one_button_per_row(self) -> None:
        keyboard = build_menu_keyboard()
        for row in keyboard.inline_keyboard:
            assert len(row) == 1

    def test_callback_data_matches(self) -> None:
        keyboard = build_menu_keyboard()
        for row, item in zip(keyboard.inline_keyboard, MENU_ITEMS, strict=True):
            expected = VisaTopicMenuCallback(action=item.action).pack()
            assert row[0].callback_data == expected

    def test_button_labels(self) -> None:
        keyboard = build_menu_keyboard()
        labels = [row[0].text for row in keyboard.inline_keyboard]
        assert "➕" in labels[0]
        assert "📋" in labels[1]
        assert "🧹" in labels[2]
```

- [ ] **Step 2: Run tests to verify they fail**

- [ ] **Step 3: Create menu.py**

```python
# visa_bot/features/topic/menu.py
"""Menu keyboard builder for visa topic."""

from collections.abc import Callable
from dataclasses import dataclass

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from visa_bot.features.topic.callbacks import VisaMenuAction, VisaTopicMenuCallback
from visa_bot.features.topic.templates import MenuTemplates


@dataclass(frozen=True, slots=True)
class MenuItem:
    """Single menu button definition."""

    action: VisaMenuAction
    label_fn: Callable[[], str]


MENU_ITEMS: list[MenuItem] = [
    MenuItem(action=VisaMenuAction.ADD_GIRL, label_fn=MenuTemplates.btn_add_girl),
    MenuItem(action=VisaMenuAction.GIRL_LIST, label_fn=MenuTemplates.btn_girl_list),
    MenuItem(action=VisaMenuAction.CLEAR, label_fn=MenuTemplates.btn_clear),
]


def build_menu_keyboard() -> InlineKeyboardMarkup:
    """Build inline keyboard from MENU_ITEMS — one button per row."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=item.label_fn(),
                    callback_data=VisaTopicMenuCallback(action=item.action).pack(),
                ),
            ]
            for item in MENU_ITEMS
        ],
    )
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/visa_bot/features/topic/test_menu.py -v`
Expected: All PASS

- [ ] **Step 5: Commit**

```bash
git add visa_bot/features/topic/menu.py tests/visa_bot/features/topic/test_menu.py
git commit -m "feat(visa): add menu keyboard builder"
```

---

## Task 5: Visa_bot — Feature skeleton (setup + auto_discover)

**Files:**
- Create: `visa_bot/features/__init__.py` (overwrite placeholder)
- Create: `visa_bot/features/topic/__init__.py` (overwrite placeholder)
- Create: `visa_bot/features/topic/handlers/__init__.py`
- Create: `tests/visa_bot/features/topic/conftest.py`
- Test: `tests/visa_bot/features/topic/test_setup.py`

- [ ] **Step 1: Add VISA__ vars to .env.test**

`setup()` asserts `settings.visa.topic_group_id is not None`. Without these, tests crash.

Add to `.env.test`:
```
VISA__TOPIC_GROUP_ID=-100123456
VISA__TOPIC_THREAD_ID=42
```

- [ ] **Step 2: Write conftest**

```python
# tests/visa_bot/features/topic/conftest.py
"""Shared fixtures for visa topic handler tests."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka

from libs.config import get_settings
from libs.models.enums import ManagerRole
from libs.models.manager import Manager
from libs.repositories.protocols import ManagerAuthChecker
from visa_bot.features.topic import setup as setup_visa_topic

_settings = get_settings()
VISA_GROUP_ID = _settings.visa.topic_group_id
VISA_THREAD_ID = _settings.visa.topic_thread_id
OWNER_TG_ID = 123456789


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


class VisaMockHolder:
    def __init__(self) -> None:
        self.manager_auth = AsyncMock(spec=ManagerAuthChecker)
        self.manager_auth.get_by_telegram_id.side_effect = lambda tid: (
            _make_owner() if tid == OWNER_TG_ID else None
        )


class _VisaMockProvider(Provider):
    scope = Scope.REQUEST

    def __init__(self, holder: VisaMockHolder) -> None:
        super().__init__()
        self._holder = holder

    @provide
    def manager_auth(self) -> ManagerAuthChecker:
        return self._holder.manager_auth


@pytest.fixture
def visa_holder() -> VisaMockHolder:
    return VisaMockHolder()


@pytest_asyncio.fixture
async def visa_dp(visa_holder: VisaMockHolder) -> AsyncIterator[Dispatcher]:
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(setup_visa_topic())
    container = make_async_container(_VisaMockProvider(visa_holder))
    setup_dishka(container=container, router=dp, auto_inject=True)
    yield dp
    await container.close()


def visa_bot_kwargs() -> dict[str, Any]:
    """Common kwargs for MockTelegramBot targeting the visa topic."""
    return {
        "chat_id": VISA_GROUP_ID,
        "chat_type": "supergroup",
        "message_thread_id": VISA_THREAD_ID,
    }
```

- [ ] **Step 3: Write setup tests**

```python
# tests/visa_bot/features/topic/test_setup.py
"""Tests for visa topic feature setup."""

from aiogram import Dispatcher, Router

from visa_bot.features import auto_discover
from visa_bot.features.topic import setup


class TestSetup:
    def test_returns_router(self) -> None:
        assert isinstance(setup(), Router)

    def test_router_name(self) -> None:
        assert setup().name == "visa_topic"

    def test_has_message_middleware(self) -> None:
        # TopicAccessMiddleware + ContentFilterMiddleware = 2
        assert len(setup().message.outer_middleware) == 2

    def test_has_callback_middleware(self) -> None:
        # TopicAccessMiddleware only
        assert len(setup().callback_query.outer_middleware) == 1


class TestAutoDiscover:
    def test_finds_topic(self) -> None:
        routers = auto_discover()
        names = [r.name for r in routers]
        assert "visa_topic" in names


class TestMiddlewareIntegration:
    async def test_content_filter_blocks_text(self, visa_dp: Dispatcher) -> None:
        from tests.mock_server import MockTelegramBot
        from tests.visa_bot.features.topic.conftest import visa_bot_kwargs

        async with MockTelegramBot(visa_dp, **visa_bot_kwargs()) as bot:
            await bot.send_message("random text")
            last = bot.get_last_bot_message()
            assert last is not None
            assert "кнопки" in last.text.lower()

    async def test_clear_works_through_middleware(self, visa_dp: Dispatcher) -> None:
        from tests.mock_server import MockTelegramBot
        from visa_bot.features.topic.callbacks import VisaMenuAction, VisaTopicMenuCallback
        from tests.visa_bot.features.topic.conftest import visa_bot_kwargs

        async with MockTelegramBot(visa_dp, **visa_bot_kwargs()) as bot:
            cb_data = VisaTopicMenuCallback(action=VisaMenuAction.CLEAR).pack()
            await bot.click_button(cb_data, message_id=1)
            answers = bot.get_callback_answers()
            assert len(answers) >= 1
```

- [ ] **Step 4: Create features/__init__.py (auto_discover)**

```python
# visa_bot/features/__init__.py
"""Auto-discover visa_bot feature routers."""

import importlib
import pkgutil
from pathlib import Path

from aiogram import Router

PRIORITY: dict[str, int] = {}


def auto_discover() -> list[Router]:
    """Auto-discover routers from feature subpackages."""
    routers: list[Router] = []
    package_path = str(Path(__file__).parent)
    for module_info in pkgutil.iter_modules([package_path]):
        if not module_info.ispkg:
            continue
        module = importlib.import_module(f".{module_info.name}", __package__)
        setup_fn = getattr(module, "setup", None)
        if callable(setup_fn):
            router = setup_fn()
            if isinstance(router, Router):
                routers.append(router)
    routers.sort(key=lambda r: PRIORITY.get(r.name or "", 0))
    return routers
```

- [ ] **Step 5: Create features/topic/handlers/__init__.py**

```python
# visa_bot/features/topic/handlers/__init__.py
"""Register all visa topic sub-routers."""

from aiogram import Router

from libs.common.clear_handler import create_clear_router
from visa_bot.features.topic.callbacks import VisaMenuAction, VisaTopicMenuCallback


def register_all(router: Router) -> None:
    """Include all visa topic sub-routers."""
    router.include_router(
        create_clear_router(
            name="visa_topic_clear",
            callback_cls=VisaTopicMenuCallback,
            action_value=VisaMenuAction.CLEAR,
            log_event="visa_messages_cleared",
        )
    )
```

- [ ] **Step 6: Create features/topic/__init__.py (setup)**

```python
# visa_bot/features/topic/__init__.py
"""Visa topic feature — menu in forum topic."""

import structlog
from aiogram import Bot, Router
from aiogram.exceptions import TelegramAPIError

from libs.common.provide_menu import provide_menu
from libs.config import get_settings
from libs.middleware import ContentFilterMiddleware
from libs.middleware.feature.topic_access import TopicAccessMiddleware
from libs.models.enums import ManagerRole
from libs.templates.topic import TopicTemplates
from visa_bot.features.topic.handlers import register_all
from visa_bot.features.topic.menu import build_menu_keyboard
from visa_bot.features.topic.templates import MenuTemplates

logger = structlog.get_logger(__name__)


def setup() -> Router:
    """Create router with topic handlers, access + content filter middleware."""
    settings = get_settings()
    assert settings.visa.topic_group_id is not None
    assert settings.visa.topic_thread_id is not None
    router = Router(name="visa_topic")

    # 1. TopicAccessMiddleware — filters by group_id + thread_id, checks role
    topic_mw = TopicAccessMiddleware(
        group_id=settings.visa.topic_group_id,
        thread_id=settings.visa.topic_thread_id,
        allowed_roles=frozenset({ManagerRole.OWNER}),
        no_access_text=TopicTemplates.no_access,
    )
    router.message.outer_middleware(topic_mw)
    router.callback_query.outer_middleware(topic_mw)

    # 2. ContentFilterMiddleware — block all messages (V3: no FSM rules)
    content_mw = ContentFilterMiddleware(
        default_msg=TopicTemplates.use_menu_buttons(),
        rules={},
    )
    router.message.outer_middleware(content_mw)

    # 3. Register handlers
    register_all(router)

    # --- Lifecycle ---
    menu_msg_id: int | None = None

    @router.startup()
    async def on_startup(bot: Bot, **_: object) -> None:
        nonlocal menu_msg_id
        menu_msg_id = await provide_menu(
            bot,
            group_id=settings.visa.topic_group_id,
            thread_id=settings.visa.topic_thread_id,
            header=MenuTemplates.header(),
            keyboard=build_menu_keyboard(),
            log_prefix="visa",
        )
        logger.info("visa_topic_startup_complete", menu_msg_id=menu_msg_id)

    @router.shutdown()
    async def on_shutdown(bot: Bot, **_: object) -> None:
        if not menu_msg_id or not settings.visa.topic_group_id:
            return
        try:
            await bot.delete_message(settings.visa.topic_group_id, menu_msg_id)
            logger.info("visa_menu_message_deleted", msg_id=menu_msg_id)
        except TelegramAPIError:
            logger.debug("visa_menu_message_delete_failed", msg_id=menu_msg_id)
        except Exception:
            logger.exception("visa_topic_shutdown_error")

    return router
```

- [ ] **Step 7: Run tests**

Run: `pytest tests/visa_bot/features/topic/test_setup.py -v`
Expected: All PASS

- [ ] **Step 8: Commit**

```bash
git add visa_bot/features/ tests/visa_bot/features/topic/conftest.py \
       tests/visa_bot/features/topic/test_setup.py .env.test
git commit -m "feat(visa): add topic feature skeleton with middleware + auto_discover"
```

---

## Task 6: Visa_bot — Providers (all 7 repos)

**Files:**
- Create: `visa_bot/providers/__init__.py`
- Create: `visa_bot/providers/{girl,passport,stay,extension,program,blacklist,post_birth}.py`
- Test: `tests/visa_bot/providers/test_providers.py`

- [ ] **Step 1: Write protocol compliance tests**

```python
# tests/visa_bot/providers/test_providers.py
"""Provider protocol compliance tests."""

from visa_bot.providers import get_all_providers
from visa_bot.repositories.protocols import (
    BlacklistReader, BlacklistWriter,
    ExtensionReader, ExtensionWriter,
    GirlByIdReader, GirlListReader, GirlWriter,
    PassportByNumberReader, PassportCurrentReader, PassportListReader, PassportWriter,
    PostBirthReader, PostBirthWriter,
    ProgramListReader, ProgramReader, ProgramWriter,
    StayListReader, StayWriter,
)


class TestGetAllProviders:
    def test_returns_7_providers(self) -> None:
        assert len(get_all_providers()) == 7

    def test_all_are_provider_instances(self) -> None:
        from dishka import Provider
        for p in get_all_providers():
            assert isinstance(p, Provider)


class TestProtocolCompliance:
    def test_girl(self) -> None:
        from visa_bot.repositories.girl_repo import GirlRepository
        assert issubclass(GirlRepository, GirlByIdReader)
        assert issubclass(GirlRepository, GirlListReader)
        assert issubclass(GirlRepository, GirlWriter)

    def test_passport(self) -> None:
        from visa_bot.repositories.passport_repo import PassportRepository
        assert issubclass(PassportRepository, PassportCurrentReader)
        assert issubclass(PassportRepository, PassportListReader)
        assert issubclass(PassportRepository, PassportWriter)
        assert issubclass(PassportRepository, PassportByNumberReader)

    def test_stay(self) -> None:
        from visa_bot.repositories.stay_repo import StayRepository
        assert issubclass(StayRepository, StayListReader)
        assert issubclass(StayRepository, StayWriter)

    def test_extension(self) -> None:
        from visa_bot.repositories.extension_repo import ExtensionRepository
        assert issubclass(ExtensionRepository, ExtensionReader)
        assert issubclass(ExtensionRepository, ExtensionWriter)

    def test_program(self) -> None:
        from visa_bot.repositories.program_repo import ProgramRepository
        assert issubclass(ProgramRepository, ProgramReader)
        assert issubclass(ProgramRepository, ProgramListReader)
        assert issubclass(ProgramRepository, ProgramWriter)

    def test_blacklist(self) -> None:
        from visa_bot.repositories.blacklist_repo import BlacklistRepository
        assert issubclass(BlacklistRepository, BlacklistReader)
        assert issubclass(BlacklistRepository, BlacklistWriter)

    def test_post_birth(self) -> None:
        from visa_bot.repositories.post_birth_repo import PostBirthRepository
        assert issubclass(PostBirthRepository, PostBirthReader)
        assert issubclass(PostBirthRepository, PostBirthWriter)
```

- [ ] **Step 2: Create all 7 provider files**

Each follows the same pattern. Example — `girl.py`:

```python
# visa_bot/providers/girl.py
"""Girl DI provider — repository + protocol aliases."""

from dishka import AnyOf, Provider, Scope, provide
from supabase import AsyncClient

from visa_bot.repositories.girl_repo import GirlRepository
from visa_bot.repositories.protocols import GirlByIdReader, GirlListReader, GirlWriter


class GirlProvider(Provider):
    """GirlRepository exposed as concrete + protocols."""

    @provide(scope=Scope.REQUEST)
    def girl_repo(
        self, client: AsyncClient,
    ) -> AnyOf[GirlRepository, GirlByIdReader, GirlListReader, GirlWriter]:
        return GirlRepository(client)
```

Repeat for: passport (4 protocols), stay (2), extension (2), program (3), blacklist (2), post_birth (2).

- [ ] **Step 3: Create providers/__init__.py**

```python
# visa_bot/providers/__init__.py
"""Auto-discover visa_bot Dishka providers."""

import importlib
import inspect
import pkgutil
from pathlib import Path

from dishka import Provider


def get_all_providers() -> list[Provider]:
    """Auto-discover Provider subclasses from all modules in this package."""
    providers: list[Provider] = []
    for module_info in pkgutil.iter_modules([str(Path(__file__).parent)]):
        module = importlib.import_module(f".{module_info.name}", __package__)
        for _name, obj in inspect.getmembers(module, inspect.isclass):
            if issubclass(obj, Provider) and obj is not Provider:
                providers.append(obj())
    return providers
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/visa_bot/providers/test_providers.py -v`
Expected: All PASS

- [ ] **Step 5: Commit**

```bash
git add visa_bot/providers/ tests/visa_bot/providers/
git commit -m "feat(visa): add Dishka providers for all 7 repositories"
```

---

## Task 7: main.py integration + rules update

**Files:**
- Modify: `main.py`
- Modify: `.claude/rules/project-structure.md`

- [ ] **Step 1: Update main.py**

Add imports:
```python
from libs.bot_info import setup_bot_info
from libs.templates.bot_description import BotDescriptionTemplates as t
from visa_bot.features import auto_discover as discover_visa_features
from visa_bot.providers import get_all_providers as get_visa_providers
```

Update `make_async_container`:
```python
container = make_async_container(
    *get_libs_providers(), *get_call_providers(), *get_visa_providers(),
)
```

Update `create_dp` — add visa features:
```python
for router in discover_visa_features():
    dp.include_router(router)
```

Add bot description in `main()` after getting `bot`:
```python
await setup_bot_info(
    bot,
    name=t.bot_name(),
    description_ru=t.description_ru(),
    description_uz=t.description_uz(),
    short_description_ru=t.short_description_ru(),
    short_description_uz=t.short_description_uz(),
)
logger.info("bot_info_set")
```

- [ ] **Step 2: Update .claude/rules/project-structure.md**

Add `libs/templates/`, `libs/common/provide_menu.py`, `libs/common/clear_handler.py`.
Add full visa_bot providers + features sections.

- [ ] **Step 3: Run all tests**

Run: `pytest tests/ -v --timeout=30`
Expected: All PASS

- [ ] **Step 4: Run linting**

Run: `ruff check . && ruff format --check . && mypy .`
Expected: Clean

- [ ] **Step 5: Commit**

```bash
git add main.py .claude/rules/project-structure.md
git commit -m "feat(visa): wire visa_bot in main.py, combined bot description"
```

---

## Rules Updated After V3

| File | Change |
|------|--------|
| `.claude/rules/project-structure.md` | Add libs/templates/, libs/common/{provide_menu,clear_handler}, visa_bot providers/features/ |
| `.claude/rules/templates.md` | Add note: shared topic texts in `libs/templates/topic.py`, domain buttons in feature templates |
| `.claude/rules/development-plan.md` | V3 marked complete |
| `PROGRESS.md` | Phase V3 entry |
