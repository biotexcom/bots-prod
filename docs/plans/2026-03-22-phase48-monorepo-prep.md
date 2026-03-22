# Phase 48: Monorepo Preparation — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Prepare call_bot for coexistence with visa_bot in a single-process monorepo — namespace all identifiers (routers, Redis keys, imports) so a second domain can be added without conflicts.

**Architecture:** Prefix all call_bot-specific names with `call_` to avoid future collisions. Make bot_info configurable. Switch pytest to asyncio auto mode. No functional changes — pure renaming/reorganization.

**Tech Stack:** aiogram 3.25+, Redis, pytest-asyncio, structlog

---

## File Structure

| Action | File | What changes |
|--------|------|-------------|
| Modify | `call_bot/features/topic/__init__.py` | Router name `"topic"` → `"call_topic"` |
| Modify | `call_bot/features/trainee/__init__.py` | Router name `"trainee"` → `"call_trainee"` |
| Modify | `call_bot/features/__init__.py` | PRIORITY key `"trainee"` → `"call_trainee"` |
| Modify | `main.py` | Explicit import aliases: `get_call_providers`, `discover_call_features` |
| Modify | `call_bot/repositories/redis_session.py` | Key prefix `"trainee:session"` → `"call:session"` |
| Modify | `call_bot/repositories/redis_call_state.py` | Key prefixes `"trainee:call"` → `"call:state"`, `"trainee:calling"` → `"call:calling"` |
| Modify | `call_bot/services/call_poller.py` | SCAN pattern `"trainee:calling:*"` → `"call:calling:*"` |
| Modify | `libs/bot_info.py` | Move templates to `call_bot/templates/bot_description.py`, make `setup_bot_info()` accept templates |
| Modify | `pyproject.toml` | `asyncio_mode = "auto"` |
| Modify | 48 test files | Remove `@pytest.mark.asyncio` decorators |
| Modify | `tests/test_main.py` | Router name assertions `"call_topic"`, `"call_trainee"` |
| Modify | `tests/repositories/test_redis_session.py` | Key prefix assertions |
| Modify | `tests/repositories/test_redis_call_state.py` | Key prefix assertions |
| Modify | `db/migrations/` | Reorganize into `libs/` + `call_bot/` subdirectories |

---

### Task 1: Rename routers + main.py imports

**Files:**
- Modify: `call_bot/features/topic/__init__.py`
- Modify: `call_bot/features/trainee/__init__.py`
- Modify: `call_bot/features/__init__.py`
- Modify: `main.py`
- Modify: `tests/test_main.py`

- [ ] **Step 1: Rename router names**

In `call_bot/features/topic/__init__.py`:
```python
# Was:
router = Router(name="topic")
# Now:
router = Router(name="call_topic")
```

In `call_bot/features/trainee/__init__.py`:
```python
# Was:
router = Router(name="trainee")
# Now:
router = Router(name="call_trainee")
```

In `call_bot/features/__init__.py`:
```python
# Was:
PRIORITY: dict[str, int] = {"trainee": -1}
# Now:
PRIORITY: dict[str, int] = {"call_trainee": -1}
```

- [ ] **Step 2: Explicit import aliases in main.py**

```python
# Was:
from call_bot.features import auto_discover
from call_bot.providers import get_all_providers
...
container = make_async_container(*get_libs_providers(), *get_all_providers())
...
    for router in auto_discover():

# Now:
from call_bot.features import auto_discover as discover_call_features
from call_bot.providers import get_all_providers as get_call_providers
...
container = make_async_container(*get_libs_providers(), *get_call_providers())
...
    for router in discover_call_features():
```

Also rename in `create_dp()`:
```python
def create_dp(storage: BaseStorage) -> Dispatcher:
    dp = Dispatcher(storage=storage, fsm_strategy=FSMStrategy.USER_IN_TOPIC)
    for mw in get_global_middleware():
        dp.update.outer_middleware(mw)
    for router in discover_call_features():
        dp.include_router(router)
    return dp
```

- [ ] **Step 3: Update test assertions**

In `tests/test_main.py`:
```python
# Was:
assert "trainee" in router_names
assert "topic" in router_names
# Now:
assert "call_trainee" in router_names
assert "call_topic" in router_names
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/test_main.py tests/features/ tests/call_bot/ -q`
Expected: all pass

- [ ] **Step 5: Commit**

```bash
git commit -m "refactor: prefix router names + main.py imports for monorepo"
```

---

### Task 2: Rename Redis key prefixes

**Files:**
- Modify: `call_bot/repositories/redis_session.py`
- Modify: `call_bot/repositories/redis_call_state.py`
- Modify: `call_bot/services/call_poller.py`
- Modify: `tests/repositories/test_redis_session.py`
- Modify: `tests/repositories/test_redis_call_state.py`

- [ ] **Step 1: Update Redis key prefixes**

In `call_bot/repositories/redis_session.py`:
```python
# Was:
_KEY_PREFIX = "trainee:session"
# Now:
_KEY_PREFIX = "call:session"
```

In `call_bot/repositories/redis_call_state.py`:
```python
# Was:
_CALL_KEY_PREFIX = "trainee:call"
_CALLING_KEY_PREFIX = "trainee:calling"
# Now:
_CALL_KEY_PREFIX = "call:state"
_CALLING_KEY_PREFIX = "call:calling"
```

In `call_bot/services/call_poller.py`, method `restore_active_pollers()`:
```python
# Was:
cursor, keys = await self._call_state._redis.scan(cursor, match="trainee:calling:*", count=100)
...
tid = int(key_str.removeprefix("trainee:calling:"))
# Now:
cursor, keys = await self._call_state._redis.scan(cursor, match="call:calling:*", count=100)
...
tid = int(key_str.removeprefix("call:calling:"))
```

- [ ] **Step 2: Update test key assertions**

Search tests for `"trainee:session"`, `"trainee:call"`, `"trainee:calling"` and replace with new prefixes. These are in `test_redis_session.py` and `test_redis_call_state.py`.

- [ ] **Step 3: Run Redis tests**

Run: `pytest tests/repositories/test_redis_session.py tests/repositories/test_redis_call_state.py tests/services/test_call_poller.py -q`
Expected: all pass

- [ ] **Step 4: Commit**

```bash
git commit -m "refactor: namespace Redis keys with call: prefix for monorepo"
```

---

### Task 3: Make bot_info configurable

**Files:**
- Modify: `libs/bot_info.py`
- Modify: `call_bot/features/topic/__init__.py`
- Modify: `tests/test_main.py`

- [ ] **Step 1: Parameterize setup_bot_info()**

Rewrite `libs/bot_info.py` — accept name + descriptions as params instead of hardcoded templates:

```python
"""Shared bot profile setup."""

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramRetryAfter

logger = structlog.get_logger(__name__)


async def setup_bot_info(
    bot: Bot,
    *,
    name: str,
    description_ru: str,
    description_uz: str,
    short_description_ru: str,
    short_description_uz: str,
) -> None:
    """Set bot name, descriptions per language at startup."""
    try:
        await bot.set_my_name(name)
        await bot.set_my_description(description_ru)
        await bot.set_my_description(description_uz, language_code="uz")
        await bot.set_my_short_description(short_description_ru)
        await bot.set_my_short_description(short_description_uz, language_code="uz")
        await bot.delete_my_commands()
    except TelegramRetryAfter as exc:
        logger.warning("bot_info_rate_limited", retry_after=exc.retry_after)
```

- [ ] **Step 2: Move templates to call_bot**

Create `call_bot/templates/bot_description.py`:

```python
"""Bot description templates — call_bot specific."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CallBotDescriptionTemplates:
    @staticmethod
    def bot_name() -> str:
        return "Call Bot"

    @staticmethod
    def description_ru() -> str:
        return (
            "Бот помогает организовать обзвон контактов: "
            "получайте списки, звоните прямо из чата "
            "и отмечайте результат каждого звонка"
        )

    @staticmethod
    def description_uz() -> str:
        return (
            "Bot kontaktlarga qo'ng'iroq qilishni tashkil etadi: "
            "ro'yxatlarni oling, chat orqali qo'ng'iroq qiling "
            "va har bir qo'ng'iroq natijasini belgilang"
        )

    @staticmethod
    def short_description_ru() -> str:
        return "Бот для организации обзвона контактов и учёта результатов звонков"

    @staticmethod
    def short_description_uz() -> str:
        return "Kontaktlarga qo'ng'iroq qilish va natijalarni hisobga olish uchun bot"
```

- [ ] **Step 3: Update topic startup to pass templates**

In `call_bot/features/topic/__init__.py`:
```python
# Was:
from libs.bot_info import setup_bot_info
...
await setup_bot_info(bot)

# Now:
from call_bot.templates.bot_description import CallBotDescriptionTemplates
from libs.bot_info import setup_bot_info
...
t = CallBotDescriptionTemplates
await setup_bot_info(
    bot,
    name=t.bot_name(),
    description_ru=t.description_ru(),
    description_uz=t.description_uz(),
    short_description_ru=t.short_description_ru(),
    short_description_uz=t.short_description_uz(),
)
```

- [ ] **Step 4: Update tests**

In `tests/test_main.py`, `TestSetupBotInfo` — update to pass required params:
```python
await setup_bot_info(
    mock_bot,
    name="Test",
    description_ru="d",
    description_uz="d",
    short_description_ru="s",
    short_description_uz="s",
)
```

- [ ] **Step 5: Run tests**

Run: `pytest tests/test_main.py tests/features/topic/test_lifecycle.py -q`
Expected: all pass

- [ ] **Step 6: Commit**

```bash
git commit -m "refactor: parameterize setup_bot_info, move templates to call_bot"
```

---

### Task 4: pytest asyncio_mode → auto + remove decorators

**Files:**
- Modify: `pyproject.toml`
- Modify: 48 test files (remove `@pytest.mark.asyncio`)

- [ ] **Step 1: Change asyncio_mode in pyproject.toml**

```toml
# Was:
asyncio_mode = "strict"
# Now:
asyncio_mode = "auto"
```

- [ ] **Step 2: Remove all @pytest.mark.asyncio decorators**

Run sed to remove all occurrences:
```bash
find tests/ -name "*.py" -exec sed -i '/@pytest.mark.asyncio$/d' {} +
find tests/ -name "*.py" -exec sed -i '/^    @pytest.mark.asyncio$/d' {} +
```

Then verify no broken blank lines with ruff:
```bash
ruff check --fix tests/
ruff format tests/
```

- [ ] **Step 3: Run full test suite**

Run: `pytest tests/ --ignore=tests/ocr --ignore=tests/providers/test_providers.py -q`
Expected: all pass (same count as before)

- [ ] **Step 4: Commit**

```bash
git commit -m "refactor: pytest asyncio_mode auto, remove 363 decorators"
```

---

### Task 5: Reorganize migrations

**Files:**
- Move: `db/migrations/*.sql` → `db/migrations/libs/` and `db/migrations/call_bot/`

- [ ] **Step 1: Create subdirectories and move files**

```bash
mkdir -p db/migrations/libs db/migrations/call_bot

# Managers = shared (libs)
mv db/migrations/003_managers.sql db/migrations/libs/
mv db/migrations/006_managers_telegram_id_unique.sql db/migrations/libs/
mv db/migrations/009_add_manager_email.sql db/migrations/libs/
mv db/migrations/011_add_manager_password.sql db/migrations/libs/

# Contacts/domain = call_bot
mv db/migrations/001_initial.sql db/migrations/call_bot/
mv db/migrations/002_add_status.sql db/migrations/call_bot/
mv db/migrations/004_cesarean_count.sql db/migrations/call_bot/
mv db/migrations/005_schema_cleanup.sql db/migrations/call_bot/
mv db/migrations/008_drop_sip_line.sql db/migrations/call_bot/
mv db/migrations/010_add_email_length_check.sql db/migrations/call_bot/
mv db/migrations/012_enum_uzbek_latin.sql db/migrations/call_bot/

# Remove orphaned index migration if exists
mv db/migrations/007_drop_orphaned_status_index.sql db/migrations/call_bot/ 2>/dev/null || true
```

- [ ] **Step 2: Commit**

```bash
git commit -m "chore: reorganize migrations into libs/ + call_bot/ subdirectories"
```

---

### Task 6: Update rules + development-plan

**Files:**
- Modify: `.claude/rules/project-structure.md`
- Modify: `.claude/rules/handlers.md`
- Modify: `.claude/rules/main.md`
- Modify: `.claude/rules/testing.md`
- Modify: `.claude/rules/development-plan.md`
- Modify: `PROGRESS.md`

- [ ] **Step 1: Update rules**

`project-structure.md`: update router names, Redis key prefixes, migration structure, bot_description.py location.

`handlers.md`: router names `"call_topic"`, `"call_trainee"`.

`main.md`: explicit import aliases `get_call_providers`, `discover_call_features`.

`testing.md`: `asyncio_mode = "auto"`, no `@pytest.mark.asyncio` needed.

- [ ] **Step 2: Update development-plan.md**

Phase 48 done, advance to Phase 49.

- [ ] **Step 3: Update PROGRESS.md**

- [ ] **Step 4: Commit**

```bash
git commit -m "docs: update rules + progress for Phase 48 monorepo prep"
```

---

## Post-work

Minimal cycle: `/lint` → `/test` → `/commit`

## Rules to Update (Phase ↔ Rules sync)

| File | What changes |
|------|-------------|
| `.claude/rules/project-structure.md` | Router names, Redis keys, migrations, bot_description.py |
| `.claude/rules/handlers.md` | `"call_topic"`, `"call_trainee"` |
| `.claude/rules/main.md` | `get_call_providers`, `discover_call_features` |
| `.claude/rules/testing.md` | `asyncio_mode = "auto"`, no decorators |
| `.claude/rules/development-plan.md` | Phase 48 done |
