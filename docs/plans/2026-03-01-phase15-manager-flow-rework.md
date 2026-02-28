# Phase 15 — Manager Flow Rework: Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add `/help` command with instruction text, configure bot info at startup (`set_my_name`, `set_my_description`, `set_my_short_description`, `set_my_commands`).

**Architecture:** Minimal changes — new templates, one new handler, one startup hook. No service/repo/middleware/dialog changes. All texts bilingual via `_t(ru, uz)`.

**Tech Stack:** aiogram 3, dishka, pytest, pytest-asyncio, structlog

---

### Task 1: Add `bot_name()`, `short_description()`, `cmd_help()` to BotDescriptionTemplates

**Files:**
- Modify: `call_bot/templates/bot_description.py`
- Modify: `tests/templates/test_bot_description.py`

**Step 1: Write failing tests**

Add to `tests/templates/test_bot_description.py`:

```python
def test_bot_name(self) -> None:
    result = BotDescriptionTemplates.bot_name()
    assert result == "Call Bot"

@pytest.mark.parametrize("lang", ["ru", "uz"])
def test_short_description(self, lang: str) -> None:
    with patch("call_bot.i18n.get_settings") as mock:
        mock.return_value.bot_lang = lang
        result = BotDescriptionTemplates.short_description()
    assert isinstance(result, str)
    assert len(result) > 0

@pytest.mark.parametrize("lang", ["ru", "uz"])
def test_cmd_help(self, lang: str) -> None:
    with patch("call_bot.i18n.get_settings") as mock:
        mock.return_value.bot_lang = lang
        result = BotDescriptionTemplates.cmd_help()
    assert isinstance(result, str)
    assert len(result) > 0
```

Add missing `import pytest` to the test file.

**Step 2: Run tests to verify they fail**

Run: `pytest tests/templates/test_bot_description.py -v`
Expected: FAIL — `AttributeError: type object 'BotDescriptionTemplates' has no attribute 'bot_name'`

**Step 3: Implement methods**

Add to `call_bot/templates/bot_description.py`:

```python
@staticmethod
def bot_name() -> str:
    return "Call Bot"

@staticmethod
def short_description() -> str:
    return _t(
        ru="Бот для организации обзвона контактов и учёта результатов звонков",
        uz="Kontaktlarga qo'ng'iroq qilish va natijalarni hisobga olish uchun bot",
    )

@staticmethod
def cmd_help() -> str:
    return _t(
        ru="Инструкция",
        uz="Ko'rsatma",
    )
```

Also update `bot_description()` with the new longer text:

```python
@staticmethod
def bot_description() -> str:
    return _t(
        ru=(
            "Бот помогает организовать обзвон контактов: "
            "получайте списки, звоните прямо из чата "
            "и отмечайте результат каждого звонка"
        ),
        uz=(
            "Bot kontaktlarga qo'ng'iroq qilishni tashkil etadi: "
            "ro'yxatlarni oling, chat orqali qo'ng'iroq qiling "
            "va har bir qo'ng'iroq natijasini belgilang"
        ),
    )
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/templates/test_bot_description.py -v`
Expected: all PASS

**Step 5: Commit**

```
feat: add bot_name, short_description, cmd_help to BotDescriptionTemplates
```

---

### Task 2: Add `help_instruction()` to ManagerTemplates

**Files:**
- Modify: `call_bot/features/manager/templates.py`
- Modify: `tests/features/manager/test_templates.py`

**Step 1: Write failing test**

Add to `tests/features/manager/test_templates.py`:

```python
@pytest.mark.parametrize("lang", ["ru", "uz"])
def test_help_instruction(self, lang: str) -> None:
    settings = type("S", (), {"bot_lang": lang})()
    with patch("call_bot.i18n.get_settings", return_value=settings):
        result = ManagerTemplates.help_instruction()
    assert isinstance(result, str)
    assert "/start" in result
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/features/manager/test_templates.py::TestManagerTemplates::test_help_instruction -v`
Expected: FAIL — `AttributeError: type object 'ManagerTemplates' has no attribute 'help_instruction'`

**Step 3: Implement method**

Add to `call_bot/features/manager/templates.py`, in the `# --- Start handler ---` section, rename existing `instruction()` to `start_greeting()` (or delete if unused — check `handlers/start.py` first; currently NOT used in start handler which goes straight to batch_list). Then add:

```python
# --- Help handler ---

@staticmethod
def help_instruction() -> str:
    return _t(
        ru=(
            "Как работать с ботом:\n\n"
            "1. Нажмите /start — вы получите список из 10 контактов\n"
            "2. Нажмите на номер контакта — откроется анкета\n"
            "3. Нажмите кнопку \U0001f4de — начнётся звонок\n"
            "4. После разговора нажмите «Результат»\n"
            "5. Отметьте: «Дозвонился» или «Не дозвонился»\n"
            "6. Бот вернёт вас к списку\n"
            "7. Когда все контакты обработаны — нажмите «Получить новый список»"
        ),
        uz=(
            "Bot bilan ishlash:\n\n"
            "1. /start bosing — 10 ta kontakt ro\u2018yxati chiqadi\n"
            "2. Kontakt raqamini bosing — anketa ochiladi\n"
            "3. \U0001f4de tugmasini bosing — qo\u2018ng\u2018iroq boshlanadi\n"
            "4. Suhbatdan so\u2018ng «Natija» tugmasini bosing\n"
            "5. Belgilang: «Javob berdi» yoki «Javob bermadi»\n"
            "6. Bot sizni ro\u2018yxatga qaytaradi\n"
            "7. Barcha kontaktlar tugagach — «Yangi ro\u2018yxat olish» bosing"
        ),
    )
```

Check if existing `instruction()` is used anywhere. If not — delete it and update its test (`test_instruction`) to test `help_instruction` instead.

**Step 4: Run tests to verify they pass**

Run: `pytest tests/features/manager/test_templates.py -v`
Expected: all PASS

**Step 5: Commit**

```
feat: add help_instruction to ManagerTemplates
```

---

### Task 3: Create `/help` handler

**Files:**
- Create: `call_bot/features/manager/handlers/help.py`
- Modify: `call_bot/features/manager/handlers/__init__.py`
- Create: `tests/features/manager/test_help_handler.py`

**Step 1: Write failing test**

Create `tests/features/manager/test_help_handler.py`:

```python
"""Tests for /help handler in manager feature."""

import pytest
from unittest.mock import AsyncMock

import pytest_asyncio
from aiogram import Dispatcher, Router
from aiogram.fsm.storage.memory import MemoryStorage
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.aiogram import setup_dishka

from call_bot.features.manager.handlers.help import create_help_router
from call_bot.models.manager import Manager
from call_bot.services.protocols import ManagerReader
from tests.strategies import MockTelegramBot


_MANAGER_TG_ID = 111222333


def _make_manager() -> Manager:
    from datetime import datetime, timezone
    return Manager(
        id=1,
        telegram_id=_MANAGER_TG_ID,
        name="Test",
        role="manager",
        is_active=True,
        created_at=datetime.now(tz=timezone.utc),
        updated_at=datetime.now(tz=timezone.utc),
    )


class _MockProvider(Provider):
    scope = Scope.REQUEST

    def __init__(self) -> None:
        super().__init__()
        self._reader = AsyncMock(spec=ManagerReader)
        self._reader.get_by_telegram_id.return_value = _make_manager()

    @provide
    def manager_reader(self) -> ManagerReader:
        return self._reader


@pytest_asyncio.fixture
async def dp():
    dp_obj = Dispatcher(storage=MemoryStorage())
    router = Router(name="test_manager")
    router.include_router(create_help_router())
    dp_obj.include_router(router)
    container = make_async_container(_MockProvider())
    setup_dishka(container=container, router=dp_obj, auto_inject=True)
    yield dp_obj
    await container.close()


class TestHelpHandler:
    @pytest.mark.asyncio
    async def test_help_returns_instruction(self, dp: Dispatcher) -> None:
        async with MockTelegramBot(dp, user_id=_MANAGER_TG_ID) as bot:
            await bot.send_message("/help")
            last = bot.get_last_bot_message()
            assert last.text is not None
            assert "/start" in last.text
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/features/manager/test_help_handler.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'call_bot.features.manager.handlers.help'`

**Step 3: Create help handler**

Create `call_bot/features/manager/handlers/help.py`:

```python
"""Handler: /help — sends usage instructions."""

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from call_bot.features.manager.templates import ManagerTemplates


def create_help_router() -> Router:
    """Create a fresh help router."""
    router = Router(name="manager_help")

    @router.message(Command("help"))
    async def on_help(message: Message) -> None:
        """Send usage instructions."""
        await message.answer(ManagerTemplates.help_instruction())

    return router
```

**Step 4: Include in `handlers/__init__.py`**

Modify `call_bot/features/manager/handlers/__init__.py`:

```python
"""Manager handlers — register all sub-routers."""

from aiogram import Router

from call_bot.features.manager.handlers.help import create_help_router
from call_bot.features.manager.handlers.start import create_start_router


def register_all(router: Router) -> None:
    """Include all handler sub-routers.

    Order matters: start_router → help_router → dialog (added in setup()).
    """
    router.include_router(create_start_router())
    router.include_router(create_help_router())
```

**Step 5: Run tests to verify they pass**

Run: `pytest tests/features/manager/test_help_handler.py -v`
Expected: PASS

**Step 6: Commit**

```
feat: add /help handler to manager feature
```

---

### Task 4: Add `_setup_bot_info()` to main.py

**Files:**
- Modify: `main.py`
- Modify: `tests/test_main.py`

**Step 1: Write failing test**

Add to `tests/test_main.py`:

```python
class TestSetupBotInfo:
    @pytest.mark.asyncio
    async def test_sets_bot_name(self) -> None:
        from main import _setup_bot_info
        mock_bot = AsyncMock()
        await _setup_bot_info(mock_bot)
        mock_bot.set_my_name.assert_called_once()
        assert mock_bot.set_my_name.call_args[0][0] == "Call Bot"

    @pytest.mark.asyncio
    async def test_sets_description(self) -> None:
        from main import _setup_bot_info
        mock_bot = AsyncMock()
        await _setup_bot_info(mock_bot)
        mock_bot.set_my_description.assert_called_once()

    @pytest.mark.asyncio
    async def test_sets_short_description(self) -> None:
        from main import _setup_bot_info
        mock_bot = AsyncMock()
        await _setup_bot_info(mock_bot)
        mock_bot.set_my_short_description.assert_called_once()

    @pytest.mark.asyncio
    async def test_sets_commands(self) -> None:
        from main import _setup_bot_info
        mock_bot = AsyncMock()
        await _setup_bot_info(mock_bot)
        mock_bot.set_my_commands.assert_called_once()
        cmds = mock_bot.set_my_commands.call_args[0][0]
        commands = [c.command for c in cmds]
        assert "start" in commands
        assert "help" in commands
```

Add `from unittest.mock import AsyncMock` to imports.

**Step 2: Run tests to verify they fail**

Run: `pytest tests/test_main.py::TestSetupBotInfo -v`
Expected: FAIL — `ImportError: cannot import name '_setup_bot_info' from 'main'`

**Step 3: Implement `_setup_bot_info()`**

Add to `main.py` (after imports, before `create_dp()`):

```python
from aiogram.types import BotCommand
from call_bot.templates.bot_description import BotDescriptionTemplates
```

```python
async def _setup_bot_info(bot: Bot) -> None:
    """Set bot name, description, and commands at startup."""
    await bot.set_my_name(BotDescriptionTemplates.bot_name())
    await bot.set_my_description(BotDescriptionTemplates.bot_description())
    await bot.set_my_short_description(BotDescriptionTemplates.short_description())
    await bot.set_my_commands([
        BotCommand(command="start", description=BotDescriptionTemplates.cmd_start()),
        BotCommand(command="help", description=BotDescriptionTemplates.cmd_help()),
    ])
```

Update `_on_startup` in `main()`:

```python
async def _on_startup() -> None:
    await provide_menu(bot)
    await _setup_bot_info(bot)
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/test_main.py -v`
Expected: all PASS

**Step 5: Commit**

```
feat: add _setup_bot_info to configure bot at startup
```

---

### Task 5: Clean up old `instruction()` method

**Files:**
- Modify: `call_bot/features/manager/templates.py`
- Modify: `tests/features/manager/test_templates.py`

**Step 1: Check if `instruction()` is used anywhere**

Run: `grep -r "\.instruction()" call_bot/` — should only find `templates.py` definition.

If unused (start handler goes straight to `batch_list`, not instruction screen):
- Delete `instruction()` from `ManagerTemplates`
- Delete `test_instruction` from `tests/features/manager/test_templates.py`

**Step 2: Run all tests**

Run: `pytest -v`
Expected: all PASS

**Step 3: Commit**

```
refactor: remove unused instruction() from ManagerTemplates
```

---

### Task 6: Post-work sequence

Run the mandatory post-work commands in order:
1. `/lint` — ruff + mypy + PyCharm diagnostics, fix all issues
2. `/test` — run all tests, fix failures
3. `/test-quality` — hypothesis + mutmut
4. `/audit` — complexity, dead code, security, typing
5. `/commit` — final commit
6. `/progress` — update PROGRESS.md
